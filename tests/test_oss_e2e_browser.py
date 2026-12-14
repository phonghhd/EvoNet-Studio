"""Headless Chromium Browser E2E Suite (Playwright) for EvoNet-Studio Pro (OSS).

Runs automatically in CI (`EVONET_REQUIRE_E2E=1`) with real Chromium to catch JS runtime errors,
missing imports (e.g. `esc is not defined`), broken subtabs, HTTP 5xx responses, Light Mode bugs,
i18n regressions, and rapid-navigation race conditions before any code ships.

When `EVONET_REQUIRE_E2E` is unset and `playwright` or Chromium is not installed locally,
skips cleanly so fast unit-only runs stay green.
"""

from __future__ import annotations

import os
import shutil
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Any, List

import pytest

REQUIRE_E2E = os.environ.get("EVONET_REQUIRE_E2E", "").strip().lower() in ("1", "true", "yes")

try:
    from playwright import sync_api as playwright_sync
except ImportError as exc:
    if REQUIRE_E2E:
        pytest.fail(f"EVONET_REQUIRE_E2E=1 is set but Playwright is not installed: {exc}")
    pytest.skip(f"Playwright not installed (optional local E2E): {exc}", allow_module_level=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import uvicorn
from evonet_studio.api.app_factory import create_studio_app
from evonet_studio.core.config import StudioConfig
from evonet_studio.engine import StudioEngine


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _launch_chromium(pw: Any) -> Any:
    """Launch headless Chromium using Playwright's bundled binary or system Chromium fallback."""
    launch_errors: List[str] = []
    explicit_bin = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH", "").strip()
    candidates: List[dict[str, Any]] = []
    if explicit_bin and Path(explicit_bin).is_file():
        candidates.append({"headless": True, "executable_path": explicit_bin, "timeout": 15000})
    candidates.append({"headless": True, "timeout": 15000})
    for sys_bin in ("/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"):
        if Path(sys_bin).is_file():
            candidates.append({"headless": True, "executable_path": sys_bin, "timeout": 15000})

    for opts in candidates:
        try:
            return pw.chromium.launch(**opts)
        except Exception as exc:
            launch_errors.append(f"{opts.get('executable_path', 'bundled')}: {exc}")
    msg = f"Chromium browser binary not available: {' | '.join(launch_errors)}"
    if REQUIRE_E2E:
        pytest.fail(msg)
    pytest.skip(msg)


@pytest.fixture(scope="module")
def live_oss_studio_url(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("e2e_oss_studio")
    cfg = StudioConfig(base_dir=tmp_dir, offline_mode=True)
    engine = StudioEngine(config=cfg, offline_mode=True)
    app = create_studio_app(engine=engine, offline_mode=True)
    port = _find_free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()

    deadline = time.time() + 15.0
    while not server.started and time.time() < deadline:
        time.sleep(0.1)
    assert server.started, "Uvicorn OSS Studio test server failed to start"
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    t.join(timeout=5.0)
    engine.close()


def test_e2e_oss_all_views_subtabs_rag_theme_and_i18n(live_oss_studio_url: str) -> None:
    """Walk every OSS view & subtab, exercise live RAG UI, toggle Light/Dark & i18n with ZERO runtime errors."""
    with playwright_sync.sync_playwright() as pw:
        browser = _launch_chromium(pw)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        page = context.new_page()

        page_errors: List[str] = []
        console_errors: List[str] = []
        server_5xx: List[str] = []

        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error" and "favicon" not in msg.text.lower()
            else None,
        )
        page.on(
            "response",
            lambda res: server_5xx.append(f"{res.status} {res.url}") if res.status >= 500 else None,
        )

        page.goto(live_oss_studio_url, wait_until="networkidle")
        assert page.locator("#view-container").is_visible()

        # 1. Walk EVERY OSS primary view and click EVERY subtab inside each view
        oss_views = ("overview", "playground", "agents", "rag", "data", "training", "deploy")
        visited_subtabs = 0
        for view in oss_views:
            nav_btn = page.locator(f'#side-nav .nav-item[data-view="{view}"]')
            assert nav_btn.count() == 1, f"Missing sidebar nav item for view '{view}'"
            nav_btn.click()
            page.wait_for_function(
                f"() => window.location.hash.replace('#', '') === '{view}' && document.querySelector('#view-container')?.innerHTML.length > 50",
                timeout=10000,
            )
            page.wait_for_timeout(150)

            # Ensure no rendered fatal error card appeared inside #view-container
            body_txt = page.locator("#view-container").inner_text()
            assert "is not defined" not in body_txt, f"JS ReferenceError rendered in view '{view}': {body_txt[:300]}"
            assert "TypeError:" not in body_txt, f"JS TypeError rendered in view '{view}': {body_txt[:300]}"

            # Click every visible subtab button in this view and confirm ARIA tab state updates
            subtabs = page.locator("#view-container .subtab-btn")
            count = subtabs.count()
            for idx in range(count):
                btn = subtabs.nth(idx)
                if btn.is_visible():
                    btn.click()
                    page.wait_for_timeout(60)
                    assert btn.get_attribute("aria-selected") == "true"
                    visited_subtabs += 1

        assert visited_subtabs >= 15, f"Expected to exercise >=15 OSS subtabs, only hit {visited_subtabs}"

        # 2. Exercise Track #3 + #4 Preact Unified AI Workspace (RAG toggle, Vision button, JSON Schema panel, live send)
        page.locator('#side-nav .nav-item[data-view="playground"]').click()
        page.wait_for_selector("#sub-unified-chat", timeout=10000)
        assert page.locator("#uw-toggle-rag").is_visible()
        assert page.locator("#btn-uw-vision").is_visible()
        assert page.locator("#uw-toggle-schema").is_visible()
        page.click("#uw-toggle-schema")
        page.wait_for_selector("#uw-schema-panel", timeout=5000)
        page.click("#uw-toggle-schema")
        page.click("#uw-toggle-rag")
        assert page.locator("#uw-toggle-rag").get_attribute("aria-pressed") == "true"
        page.click("#btn-uw-settings")
        page.wait_for_selector("#uw-backend", timeout=5000)
        page.locator(".uw-drawer button:has-text('✕')").click()
        page.fill("#uw-input", "Xin chào EvoNet AI Workspace!")
        page.click("#btn-uw-send")
        page.wait_for_selector("#uw-chat-box .uw-msg-bot", timeout=15000)
        page.click("#btn-uw-mode-ws")
        page.wait_for_selector("#uw-ws-select", timeout=5000)
        page.click("#btn-uw-mode-chat")

        # 3. Exercise Track #1 + #3 Preact RAG Studio UI end-to-end (ONNX/FTS5 status card + ingest + query)
        page.locator('#side-nav .nav-item[data-view="rag"]').click()
        page.wait_for_selector("#rag-embed-card", timeout=10000)
        assert page.locator("#btn-rag-onnx-setup").is_visible()
        assert page.locator("#btn-rag-reindex").is_visible()
        assert page.locator("#btn-rag-open-workspace").is_visible()
        page.locator("#btn-rag-ingest").click()
        page.wait_for_timeout(400)
        page.locator("#btn-rag-ask").click()
        page.wait_for_selector("#rag-visual .metric-grid", timeout=10000)

        # 4. Verify Dark -> Light -> Dark theme toggle
        page.click("#btn-theme-toggle")
        assert page.locator("html").get_attribute("data-theme") == "light"
        page.wait_for_timeout(80)
        page.click("#btn-theme-toggle")
        assert page.locator("html").get_attribute("data-theme") == "dark"

        # 5. Exercise 8-Language Switcher reactivity on Preact keyed i18n (VI -> EN -> VI)
        page.click("#btn-lang-toggle")
        page.wait_for_selector('#lang-menu [data-lang="en"]', timeout=5000)
        page.click('#lang-menu [data-lang="en"]')
        page.wait_for_timeout(150)
        assert "AI Workspace" in page.locator("#btn-rag-open-workspace").inner_text()
        page.click("#btn-lang-toggle")
        page.click('#lang-menu [data-lang="vi"]')
        page.wait_for_timeout(150)

        # 6. Rapid tab switching stress test (exercises Preact unmount + AbortController + navRenderSeq race guard)
        for view in ("playground", "data", "training", "deploy", "overview", "rag"):
            page.locator(f'#side-nav .nav-item[data-view="{view}"]').click()
        page.wait_for_selector("#sub-vaidb", timeout=10000)
        page.wait_for_timeout(200)

        assert not page_errors, f"Uncaught browser pageerror(s): {page_errors}"
        assert not console_errors, f"Browser console.error(s): {console_errors}"
        assert not server_5xx, f"HTTP 5xx server error(s) during E2E walkthrough: {server_5xx}"

        context.close()
        browser.close()
