#!/usr/bin/env bash
# ==============================================================================
# EvoNet-Studio Production Backup & Disaster-Recovery Utility
# Features:
#   - Hot SQLite `.backup` snapshots (safe on live .vaidb, compute_queue.db, gateway_keys.db)
#   - Optional PostgreSQL `pg_dump` when EVONET_DATABASE_URL is set
#   - SHA-256 integrity manifest + optional AES-256-CBC (PBKDF2) encryption
#   - Path-traversal-safe archive validation before restore
#
# Usage:
#   ./scripts/backup_restore.sh backup  <backup_dir> [--data-dir data] [--outputs-dir outputs]
#   ./scripts/backup_restore.sh restore <archive_file> [--data-dir data] [--verify-only]
# ==============================================================================
set -euo pipefail

CMD="${1:-}"
shift || true

usage() {
  echo "Usage:"
  echo "  $0 backup  <backup_dir>   [--data-dir data] [--outputs-dir outputs]"
  echo "  $0 restore <archive_file> [--data-dir data] [--verify-only]"
  exit 2
}

[ -n "$CMD" ] || usage

DATA_DIR="${EVONET_DATA_DIR:-data}"
OUTPUTS_DIR="outputs"
VERIFY_ONLY="false"
TARGET="${1:-}"
shift || true
[ -n "$TARGET" ] || usage

while [ $# -gt 0 ]; do
  case "$1" in
    --data-dir)    DATA_DIR="${2:-data}"; shift 2 ;;
    --outputs-dir) OUTPUTS_DIR="${2:-outputs}"; shift 2 ;;
    --verify-only) VERIFY_ONLY="true"; shift ;;
    *) echo "Unknown flag: $1" >&2; usage ;;
  esac
done

sha256_file() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    shasum -a 256 "$1" | awk '{print $1}'
  fi
}

_CLEANUP_DIR=""
cleanup_tmp() {
  if [ -n "${_CLEANUP_DIR:-}" ] && [ -d "$_CLEANUP_DIR" ]; then
    rm -rf "$_CLEANUP_DIR"
  fi
}
trap cleanup_tmp EXIT

do_backup() {
  local backup_dir="$1"
  mkdir -p "$backup_dir"
  local ts
  ts="$(date -u +%Y%m%dT%H%M%SZ)"
  _CLEANUP_DIR="$(mktemp -d)"
  local stage="$_CLEANUP_DIR"

  mkdir -p "$stage/data"
  if [ -d "$DATA_DIR" ]; then
    # Copy non-SQLite files first, then take consistent hot snapshots of SQLite DBs via Python sqlite3.backup
    python3 - "$DATA_DIR" "$stage/data" <<'PYEOF'
import os, shutil, sqlite3, sys
from pathlib import Path

src_root = Path(sys.argv[1]).resolve()
dst_root = Path(sys.argv[2]).resolve()
sqlite_exts = {".db", ".sqlite", ".sqlite3", ".vaidb"}

for item in sorted(src_root.rglob("*")):
    rel = item.relative_to(src_root)
    if any(part in ("__pycache__",) for part in rel.parts):
        continue
    if item.name.endswith(("-wal", "-shm", "-journal")):
        continue
    dest = dst_root / rel
    if item.is_dir():
        dest.mkdir(parents=True, exist_ok=True)
    elif item.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        if item.suffix.lower() in sqlite_exts:
            try:
                src_conn = sqlite3.connect(f"file:{item}?mode=ro", uri=True)
                dst_conn = sqlite3.connect(str(dest))
                with dst_conn:
                    src_conn.backup(dst_conn)
                dst_conn.close()
                src_conn.close()
                continue
            except Exception:
                pass
        shutil.copy2(item, dest)
PYEOF
  fi

  # Optional PostgreSQL dump when Tier 3 HA PostgreSQL is configured
  if [ -n "${EVONET_DATABASE_URL:-}" ] && command -v pg_dump >/dev/null 2>&1; then
    pg_dump --format=custom --no-owner --no-acl "$EVONET_DATABASE_URL" > "$stage/postgres.dump"
  fi

  local archive_base="$backup_dir/evonet-backup-${ts}.tar.gz"
  tar -C "$stage" -czf "$archive_base" .

  local final_archive="$archive_base"
  if [ -n "${EVONET_BACKUP_PASSPHRASE:-}" ]; then
    final_archive="${archive_base}.enc"
    openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt \
      -in "$archive_base" -out "$final_archive" -pass env:EVONET_BACKUP_PASSPHRASE
    rm -f "$archive_base"
  fi

  local digest
  digest="$(sha256_file "$final_archive")"
  echo "${digest}  $(basename "$final_archive")" > "${final_archive}.sha256"
  echo "BACKUP_OK archive=${final_archive} sha256=${digest}"
}

do_restore() {
  local archive="$1"
  [ -f "$archive" ] || { echo "Backup archive not found: $archive" >&2; exit 1; }

  # Verify SHA-256 sidecar if present
  if [ -f "${archive}.sha256" ]; then
    local expected actual
    expected="$(awk '{print $1}' "${archive}.sha256")"
    actual="$(sha256_file "$archive")"
    if [ "$expected" != "$actual" ]; then
      echo "SHA-256 integrity mismatch! expected=$expected actual=$actual" >&2
      exit 1
    fi
  fi

  _CLEANUP_DIR="$(mktemp -d)"
  local tmp="$_CLEANUP_DIR"

  local tar_file="$archive"
  if [[ "$archive" == *.enc ]]; then
    [ -n "${EVONET_BACKUP_PASSPHRASE:-}" ] || { echo "EVONET_BACKUP_PASSPHRASE required for encrypted archive." >&2; exit 1; }
    tar_file="$tmp/decrypted.tar.gz"
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 \
      -in "$archive" -out "$tar_file" -pass env:EVONET_BACKUP_PASSPHRASE
  fi

  # Security check: verify archive contains zero absolute paths or '..' traversal entries
  python3 - "$tar_file" <<'PYEOF'
import sys, tarfile
with tarfile.open(sys.argv[1], "r:gz") as tf:
    for m in tf.getmembers():
        if m.name.startswith("/") or ".." in m.name.split("/"):
            raise SystemExit(f"Unsafe tar entry rejected: {m.name}")
        if m.issym() or m.islnk():
            raise SystemExit(f"Symlink/hardlink entry rejected: {m.name}")
print("ARCHIVE_SAFE_OK")
PYEOF

  if [ "$VERIFY_ONLY" = "true" ]; then
    echo "VERIFY_ONLY_OK archive=${archive}"
    return 0
  fi

  mkdir -p "$tmp/extracted"
  tar -C "$tmp/extracted" -xzf "$tar_file"
  if [ -d "$tmp/extracted/data" ]; then
    mkdir -p "$DATA_DIR"
    cp -a "$tmp/extracted/data/." "$DATA_DIR/"
  fi
  echo "RESTORE_OK data_dir=${DATA_DIR}"
}

case "$CMD" in
  backup)  do_backup "$TARGET" ;;
  restore) do_restore "$TARGET" ;;
  *) usage ;;
esac
