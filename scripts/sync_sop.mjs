#!/usr/bin/env node
/**
 * projectxyy-combat SOP GitHub auto-sync (macOS + Windows cross-platform).
 * Modes:
 *   (default)    SessionStart hook: 30-min throttle, skips if dirty, spawns detached --worker pull.
 *   --worker     Internal detached background `git pull --ff-only --quiet`.
 *   --force      Manual synchronous pull with human-readable output (still never overwrites dirty tree).
 *   --self-test  Assert-based unit check.
 */
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const THROTTLE_MS = 30 * 60 * 1000;
const __filename = fileURLToPath(import.meta.url);
const PLUGIN_DIR = path.resolve(path.dirname(__filename), "..");
const STATE_FILE = path.join(PLUGIN_DIR, ".sync_state");
const LOG_FILE = path.join(PLUGIN_DIR, ".sync_last.log");

const gitEnv = { ...process.env, GIT_TERMINAL_PROMPT: "0" };

function runGit(args, timeout = 15000) {
  return execFileSync("git", args, {
    cwd: PLUGIN_DIR,
    env: gitEnv,
    encoding: "utf8",
    timeout,
    stdio: ["ignore", "pipe", "pipe"],
  }).trim();
}

function isDirty() {
  return runGit(["status", "--porcelain"], 3000).length > 0;
}

function shouldThrottle(nowMs, statePath = STATE_FILE, throttleMs = THROTTLE_MS) {
  try {
    const last = Number(fs.readFileSync(statePath, "utf8").trim());
    return Number.isFinite(last) && nowMs - last < throttleMs;
  } catch {
    return false;
  }
}

function touchState(nowMs = Date.now()) {
  try {
    fs.writeFileSync(STATE_FILE, String(nowMs), "utf8");
  } catch {}
}

function writeLog(msg) {
  try {
    fs.writeFileSync(LOG_FILE, `${new Date().toISOString()} ${msg}\n`, "utf8");
  } catch {}
}

function formatHookNotice(text) {
  return JSON.stringify({
    injectSteps: [{ systemMessage: { systemMessage: text } }],
  });
}

function runWorker() {
  if (!fs.existsSync(path.join(PLUGIN_DIR, ".git"))) return;
  try {
    if (isDirty()) {
      writeLog("SKIP dirty");
      return;
    }
    const before = runGit(["rev-parse", "--short", "HEAD"], 3000);
    runGit(["pull", "--ff-only", "--quiet"], 15000);
    const after = runGit(["rev-parse", "--short", "HEAD"], 3000);
    writeLog(before === after ? `OK up-to-date (${after})` : `OK updated ${before}..${after}`);
  } catch (err) {
    writeLog(`ERR ${(err?.stderr || err?.message || String(err)).toString().trim().slice(0, 200)}`);
  }
}

function runForce() {
  if (!fs.existsSync(path.join(PLUGIN_DIR, ".git"))) {
    console.error("[projectxyy-combat] Not a git repository:", PLUGIN_DIR);
    process.exit(1);
  }
  if (isDirty()) {
    console.log("[projectxyy-combat] 检测到本地有未提交改动，已跳过拉取（避免覆盖）。");
    console.log(runGit(["status", "--short"], 3000));
    process.exit(0);
  }
  const before = runGit(["rev-parse", "--short", "HEAD"], 3000);
  runGit(["pull", "--ff-only"], 20000);
  const after = runGit(["rev-parse", "--short", "HEAD"], 3000);
  touchState();
  if (before === after) {
    console.log(`[projectxyy-combat] 已是最新 (${after})。`);
    writeLog(`FORCE up-to-date (${after})`);
  } else {
    const diff = runGit(["diff", "--stat", `${before}..${after}`], 3000);
    console.log(`[projectxyy-combat] 已更新 ${before} -> ${after}:\n${diff}`);
    writeLog(`FORCE updated ${before}..${after}`);
  }
}

function runHook() {
  if (!fs.existsSync(path.join(PLUGIN_DIR, ".git"))) {
    process.stdout.write("{}\n");
    return;
  }
  const now = Date.now();
  if (shouldThrottle(now)) {
    process.stdout.write("{}\n");
    return;
  }
  touchState(now);
  try {
    if (isDirty()) {
      const notice =
        "[projectxyy-combat] 检测到本地 SOP 插件有未提交改动，已跳过本次自动拉取（确认改动无误后可推送至 GitHub）。";
      process.stdout.write(formatHookNotice(notice) + "\n");
      writeLog("HOOK skip dirty");
      return;
    }
    const child = spawn(process.execPath, [__filename, "--worker"], {
      cwd: PLUGIN_DIR,
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    });
    child.unref();
  } catch {}
  process.stdout.write("{}\n");
}

function runSelfTest() {
  const tmp = path.join(PLUGIN_DIR, ".sync_state.test");
  try {
    assert.equal(shouldThrottle(1000, tmp, 500), false);
    fs.writeFileSync(tmp, "1000", "utf8");
    assert.equal(shouldThrottle(1200, tmp, 500), true);
    assert.equal(shouldThrottle(1600, tmp, 500), false);
    const parsed = JSON.parse(formatHookNotice("hello"));
    assert.equal(parsed.injectSteps[0].systemMessage.systemMessage, "hello");
    console.log("sync_sop.mjs self-test PASSED");
  } finally {
    try { fs.unlinkSync(tmp); } catch {}
  }
}

const arg = process.argv[2];
if (arg === "--worker") runWorker();
else if (arg === "--force") runForce();
else if (arg === "--self-test") runSelfTest();
else runHook();
