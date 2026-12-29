import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import preact from "@preact/preset-vite";
import { build } from "vite";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(__dirname, "..");
const testsDir = path.join(frontendDir, "tests");

const allFiles = fs
  .readdirSync(testsDir)
  .sort()
  .map((name) => path.join(testsDir, name));

const tsTests = allFiles.filter((f) => /\.test\.tsx?$/.test(f));
const mjsTests = allFiles.filter((f) => /\.test\.mjs$/.test(f));

const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "evonet-fe-tests-"));

try {
  const compiledTests = [];

  if (tsTests.length > 0) {
    const inputMap = {};
    for (const file of tsTests) {
      const base = path.basename(file).replace(/\.tsx?$/, "");
      inputMap[base] = file;
    }

    await build({
      root: frontendDir,
      configFile: false,
      logLevel: "error",
      plugins: [preact()],
      build: {
        outDir: tmpDir,
        emptyOutDir: true,
        target: "node22",
        sourcemap: false,
        minify: false,
        lib: {
          entry: inputMap,
          formats: ["es"],
          fileName: (_fmt, entryName) => `${entryName}.mjs`,
        },
        rollupOptions: {
          external: [/^node:/],
        },
      },
    });

    for (const base of Object.keys(inputMap)) {
      compiledTests.push(path.join(tmpDir, `${base}.mjs`));
    }
  }

  const testTargets = [...compiledTests, ...mjsTests];
  if (testTargets.length === 0) {
    console.error("No test files found under frontend/tests/");
    process.exit(1);
  }

  const res = spawnSync(process.execPath, ["--test", ...testTargets], {
    cwd: frontendDir,
    stdio: "inherit",
    env: {
      ...process.env,
      EVONET_REPO_ROOT: path.resolve(frontendDir, ".."),
    },
  });

  process.exit(res.status ?? 1);
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
