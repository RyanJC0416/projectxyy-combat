#!/usr/bin/env node
/**
 * projectxyy-combat SOP GitHub + 凡尘劫知识库文风 skill 双路自动同步（macOS + Windows 跨平台）。
 * Modes:
 *   (default)    SessionStart hook: 30-min throttle, spawns detached --worker (Git pull + KB 3-skill sync).
 *   --worker     Internal detached background worker (skips git pull if dirty; always syncs KB skills to global dirs).
 *   --force      Manual synchronous sync for both GitHub SOP and KB 3 narrative skills (supports --yes, --base, --target).
 *   --check-kb   Check KB narrative skill versions & SHA256 only (exit 0=current, 3=stale, 1=error).
 *   --self-test  Assert-based unit tests (throttle, hook JSON, path guard, mock HTTP KB sync).
 */
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import https from "node:https";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const THROTTLE_MS = 30 * 60 * 1000;
const KB_DEFAULT_BASE = process.env.FCJ_KB_BASE || "http://192.168.20.246:8080";
const KB_STYLE_DIR = "00_总览/叙事文本规范";
const KB_MARKER = ".fcj_manifest.json";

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

function sha256Hex(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function quotePath(p) {
  return p.split("/").map(encodeURIComponent).join("/");
}

function httpGetBuffer(urlStr, timeoutMs = 8000) {
  return new Promise((resolve, reject) => {
    const u = new URL(urlStr);
    const mod = u.protocol === "https:" ? https : http;
    const req = mod.get(u, { timeout: timeoutMs }, (res) => {
      if (res.statusCode !== 200) {
        res.resume();
        reject(new Error(`HTTP ${res.statusCode}`));
        return;
      }
      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => resolve(Buffer.concat(chunks)));
      res.on("error", reject);
    });
    req.on("timeout", () => req.destroy(new Error(`timeout (${timeoutMs}ms)`)));
    req.on("error", reject);
  });
}

function fetchKbFile(base, rel, timeoutMs = 15000) {
  const cleanBase = base.replace(/\/+$/, "");
  const encoded = quotePath(`${KB_STYLE_DIR}/${rel}`);
  return httpGetBuffer(`${cleanBase}/api/download?path=${encoded}`, timeoutMs);
}

function defaultKbTargets(homeDir = os.homedir(), env = process.env) {
  const raw = [
    env.GEMINI_HOME
      ? path.join(env.GEMINI_HOME, "config", "skills")
      : path.join(homeDir, ".gemini", "config", "skills"),
  ];
  if (fs.existsSync(path.join(homeDir, ".codebuddy"))) {
    raw.push(path.join(homeDir, ".codebuddy", "skills"));
  }
  if (fs.existsSync(path.join(homeDir, ".workbuddy"))) {
    raw.push(path.join(homeDir, ".workbuddy", "skills"));
  }
  return [...new Set(raw.map((p) => path.resolve(p)))];
}

function safeSkillFile(skillDir, rel) {
  const root = path.resolve(skillDir);
  const dest = path.resolve(root, rel);
  if (dest !== root && !dest.startsWith(root + path.sep)) {
    throw new Error(`unsafe manifest path: ${rel}`);
  }
  return dest;
}

function readMarker(skillDir) {
  const p = path.join(skillDir, KB_MARKER);
  if (!fs.existsSync(p)) return null;
  try {
    return JSON.parse(fs.readFileSync(p, "utf8"));
  } catch {
    return {};
  }
}

function isDanglingSymlink(p) {
  try {
    return fs.lstatSync(p).isSymbolicLink() && !fs.existsSync(p);
  } catch {
    return false;
  }
}

function isSkillCurrent(skillDir, spec, version) {
  const m = readMarker(skillDir);
  if (!m || m.version !== version) return false;
  for (const f of spec.files || []) {
    let p;
    try {
      p = safeSkillFile(skillDir, f.install_path);
    } catch {
      return false;
    }
    if (!fs.existsSync(p) || !fs.statSync(p).isFile()) return false;
    if (sha256Hex(fs.readFileSync(p)) !== f.sha256) return false;
  }
  return true;
}

async function syncOneSkill({ base, root, name, spec, version, yes, check, fileTimeoutMs }) {
  const skillDir = path.join(root, name);
  if (isSkillCurrent(skillDir, spec, version)) return { status: "current", changed: 0 };
  if (check) return { status: "stale", changed: 0 };

  if (isDanglingSymlink(skillDir)) {
    fs.unlinkSync(skillDir);
  }

  const marker = readMarker(skillDir);
  if (fs.existsSync(skillDir) && marker === null && fs.readdirSync(skillDir).length > 0 && !yes) {
    return { status: "skipped", changed: 0 };
  }

  const downloaded = new Map();
  for (const f of spec.files || []) {
    safeSkillFile(skillDir, f.install_path);
    let buf = null;
    let ok = false;
    for (let attempt = 0; attempt < 2; attempt++) {
      buf = await fetchKbFile(base, f.path, fileTimeoutMs);
      if (sha256Hex(buf) === f.sha256) {
        ok = true;
        break;
      }
    }
    if (!ok) {
      throw new Error(`${name}/${f.install_path} SHA256 校验失败，本机文件未改动`);
    }
    downloaded.set(f.install_path, buf);
  }

  let changed = 0;
  for (const [rel, buf] of downloaded.entries()) {
    const dest = safeSkillFile(skillDir, rel);
    if (fs.existsSync(dest) && fs.statSync(dest).isFile() && Buffer.compare(fs.readFileSync(dest), buf) === 0) {
      continue;
    }
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, buf);
    changed += 1;
  }

  for (const rel of marker?.files || []) {
    if (downloaded.has(rel)) continue;
    try {
      const stale = safeSkillFile(skillDir, rel);
      if (fs.existsSync(stale) && fs.statSync(stale).isFile()) {
        fs.unlinkSync(stale);
        changed += 1;
      }
    } catch {}
  }

  fs.mkdirSync(skillDir, { recursive: true });
  const markerData = {
    version,
    installed_at: new Date().toISOString().slice(0, 19),
    source: base,
    files: [...downloaded.keys()].sort(),
  };
  fs.writeFileSync(path.join(skillDir, KB_MARKER), JSON.stringify(markerData, null, 1), "utf8");
  return { status: "updated", changed };
}

async function syncKbSkills({
  base = KB_DEFAULT_BASE,
  targets = defaultKbTargets(),
  yes = false,
  check = false,
  manifestTimeoutMs = 5000,
  fileTimeoutMs = 15000,
} = {}) {
  const raw = await fetchKbFile(base, "manifest.json", manifestTimeoutMs);
  const manifest = JSON.parse(raw.toString("utf8"));
  const version = manifest.version;
  if (!version || !manifest.skills || typeof manifest.skills !== "object") {
    throw new Error("invalid manifest.json");
  }

  const statuses = [];
  const skipped = [];
  let totalChanged = 0;

  for (const root of targets) {
    for (const [name, spec] of Object.entries(manifest.skills)) {
      const { status, changed } = await syncOneSkill({
        base,
        root,
        name,
        spec,
        version,
        yes,
        check,
        fileTimeoutMs,
      });
      statuses.push(status);
      totalChanged += changed;
      if (status === "skipped") skipped.push(path.join(root, name));
    }
  }
  return { version, targets, statuses, totalChanged, skipped };
}

function parseCliOpts(argv) {
  let base = KB_DEFAULT_BASE;
  let yes = false;
  const targets = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--yes") yes = true;
    else if (a === "--base" && argv[i + 1]) base = argv[++i];
    else if (a === "--target" && argv[i + 1]) {
      const t = argv[++i].replace(/^~(?=$|[\\/])/, os.homedir());
      targets.push(path.resolve(t));
    }
  }
  return { base, yes, targets: targets.length ? [...new Set(targets)] : defaultKbTargets() };
}

async function runWorker() {
  let gitStatus = "no-git";
  if (fs.existsSync(path.join(PLUGIN_DIR, ".git"))) {
    try {
      if (isDirty()) {
        gitStatus = "skip-dirty";
      } else {
        const before = runGit(["rev-parse", "--short", "HEAD"], 3000);
        runGit(["pull", "--ff-only", "--quiet"], 15000);
        const after = runGit(["rev-parse", "--short", "HEAD"], 3000);
        gitStatus = before === after ? `up-to-date(${after})` : `updated(${before}..${after})`;
      }
    } catch (err) {
      gitStatus = `err(${(err?.stderr || err?.message || String(err)).toString().trim().slice(0, 120)})`;
    }
  }

  let kbStatus = "skip";
  try {
    const r = await syncKbSkills({ manifestTimeoutMs: 3000, fileTimeoutMs: 12000 });
    if (r.totalChanged > 0) kbStatus = `updated(${r.version},+${r.totalChanged})`;
    else if (r.skipped.length > 0) kbStatus = `skipped(${r.skipped.length})`;
    else kbStatus = `current(${r.version})`;
  } catch (err) {
    kbStatus = `offline(${(err?.message || String(err)).slice(0, 120)})`;
  }

  writeLog(`git=${gitStatus} kb=${kbStatus}`);
}

async function runForce(argv) {
  const opts = parseCliOpts(argv);
  if (!fs.existsSync(path.join(PLUGIN_DIR, ".git"))) {
    console.error("[projectxyy-combat] Not a git repository:", PLUGIN_DIR);
    process.exit(1);
  }
  let gitLog = "";
  if (isDirty()) {
    console.log("[projectxyy-combat] 检测到本地有未提交改动，已跳过 Git 拉取（避免覆盖）。");
    console.log(runGit(["status", "--short"], 3000));
    gitLog = "dirty-skip";
  } else {
    const before = runGit(["rev-parse", "--short", "HEAD"], 3000);
    runGit(["pull", "--ff-only"], 20000);
    const after = runGit(["rev-parse", "--short", "HEAD"], 3000);
    if (before === after) {
      console.log(`[projectxyy-combat] GitHub SOP 已是最新 (${after})。`);
      gitLog = `up-to-date(${after})`;
    } else {
      const diff = runGit(["diff", "--stat", `${before}..${after}`], 3000);
      console.log(`[projectxyy-combat] GitHub SOP 已更新 ${before} -> ${after}:\n${diff}`);
      gitLog = `updated(${before}..${after})`;
    }
  }

  let kbLog = "";
  try {
    const r = await syncKbSkills({ base: opts.base, targets: opts.targets, yes: opts.yes });
    const where = r.targets.join("、");
    if (r.skipped.length) {
      console.log(`[fcj-kb] [跳过] 以下目录已有未标记的 skill，未确认覆盖：${r.skipped.join("；")}`);
      console.log("[fcj-kb] 确认要用知识库版本覆盖时，加 --yes 重新运行。");
    }
    if (r.totalChanged > 0) {
      console.log(`[fcj-kb] [已更新] 凡尘劫文风 skill 已更新到版本 ${r.version}，共写入或删除 ${r.totalChanged} 个文件：${where}`);
      console.log("[fcj-kb] 新装或更新的 skill 需要新开会话才会被 AI 加载。");
      kbLog = `updated(${r.version},+${r.totalChanged})`;
    } else if (!r.skipped.length) {
      console.log(`[fcj-kb] [最新] 凡尘劫文风 skill 已是最新（版本 ${r.version}）：${where}`);
      kbLog = `current(${r.version})`;
    } else {
      kbLog = `skipped(${r.skipped.length})`;
    }
  } catch (err) {
    console.log(`[fcj-kb] [未同步] 读不到知识库清单（${opts.base}）：${err?.message || err}`);
    console.log("[fcj-kb] 若需撰写叙事文本，请确认内网连接后重试，或直接读取知识库规范文档。");
    kbLog = `err(${(err?.message || String(err)).slice(0, 80)})`;
  }

  touchState();
  writeLog(`FORCE git=${gitLog} kb=${kbLog}`);
}

async function runCheckKb(argv) {
  const opts = parseCliOpts(argv);
  try {
    const r = await syncKbSkills({ base: opts.base, targets: opts.targets, check: true });
    const where = r.targets.join("、");
    if (r.statuses.every((s) => s === "current")) {
      console.log(`[最新] 凡尘劫文风 skill 已是最新（版本 ${r.version}）：${where}`);
      process.exit(0);
    }
    console.log(`[需更新] 本机 skill 不是最新（知识库版本 ${r.version}）：${where}`);
    process.exit(3);
  } catch (err) {
    console.error(`[失败] 读不到知识库清单（${opts.base}）：${err?.message || err}`);
    process.exit(1);
  }
}

function runHook() {
  const now = Date.now();
  if (shouldThrottle(now)) {
    process.stdout.write("{}\n");
    return;
  }
  touchState(now);
  let output = "{}\n";
  try {
    if (fs.existsSync(path.join(PLUGIN_DIR, ".git")) && isDirty()) {
      const notice =
        "[projectxyy-combat] 检测到本地 SOP 插件有未提交改动，已跳过本次 Git 自动拉取（确认改动无误后可推送至 GitHub；知识库文风 skill 仍在后台同步）。";
      output = formatHookNotice(notice) + "\n";
    }
    const child = spawn(process.execPath, [__filename, "--worker"], {
      cwd: PLUGIN_DIR,
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    });
    child.unref();
  } catch {}
  process.stdout.write(output);
}

async function runSelfTest() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "projectxyy-sync-test-"));
  let server = null;
  try {
    const statePath = path.join(tmpDir, ".sync_state");
    assert.equal(shouldThrottle(1000, statePath, 500), false);
    fs.writeFileSync(statePath, "1000", "utf8");
    assert.equal(shouldThrottle(1200, statePath, 500), true);
    assert.equal(shouldThrottle(1600, statePath, 500), false);

    const parsed = JSON.parse(formatHookNotice("hello"));
    assert.equal(parsed.injectSteps[0].systemMessage.systemMessage, "hello");

    assert.throws(() => safeSkillFile(tmpDir, "../escape.txt"), /unsafe manifest path/);

    const fakeHome = path.join(tmpDir, "home");
    fs.mkdirSync(path.join(fakeHome, ".workbuddy"), { recursive: true });
    const dt = defaultKbTargets(fakeHome, {});
    assert.equal(dt.length, 2);
    assert.ok(dt[0].endsWith(path.join(".gemini", "config", "skills")));
    assert.ok(dt[1].endsWith(path.join(".workbuddy", "skills")));

    // Mock KB HTTP server
    const f1 = Buffer.from("# Skill A v1\nline2\n", "utf8");
    const f2 = Buffer.from("obsolete file\n", "utf8");
    const f1v2 = Buffer.from("# Skill A v2\n", "utf8");
    let currentManifest = {
      version: "2026.12.16-test1",
      skills: {
        "demo-skill": {
          files: [
            { path: "skills/demo-skill/SKILL.md", install_path: "SKILL.md", sha256: sha256Hex(f1) },
            { path: "skills/demo-skill/old.txt", install_path: "old.txt", sha256: sha256Hex(f2) },
          ],
        },
      },
    };
    const fileMap = new Map([
      [`${KB_STYLE_DIR}/skills/demo-skill/SKILL.md`, () => (currentManifest.version.endsWith("1") ? f1 : f1v2)],
      [`${KB_STYLE_DIR}/skills/demo-skill/old.txt`, () => f2],
    ]);

    server = http.createServer((req, res) => {
      const u = new URL(req.url, "http://127.0.0.1");
      const p = u.searchParams.get("path");
      if (p === `${KB_STYLE_DIR}/manifest.json`) {
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify(currentManifest));
        return;
      }
      if (fileMap.has(p)) {
        res.writeHead(200);
        res.end(fileMap.get(p)());
        return;
      }
      res.writeHead(404);
      res.end("not found");
    });
    await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
    const base = `http://127.0.0.1:${server.address().port}`;
    const targetDir = path.join(tmpDir, "skills");

    // 1. Dangling symlink at skillDir gets auto-cleaned on install
    fs.mkdirSync(targetDir, { recursive: true });
    fs.symlinkSync(path.join(tmpDir, "nonexistent-target"), path.join(targetDir, "demo-skill"));
    const r1 = await syncKbSkills({ base, targets: [targetDir] });
    assert.equal(r1.totalChanged, 2);
    assert.deepEqual(r1.statuses, ["updated"]);
    assert.equal(fs.readFileSync(path.join(targetDir, "demo-skill", "SKILL.md"), "utf8"), f1.toString("utf8"));

    // 2. Check mode reports current
    const rCheck = await syncKbSkills({ base, targets: [targetDir], check: true });
    assert.deepEqual(rCheck.statuses, ["current"]);

    // 3. Version bump deletes removed file from old marker, preserves extra untracked file
    fs.writeFileSync(path.join(targetDir, "demo-skill", "keep.txt"), "keep", "utf8");
    currentManifest = {
      version: "2026.12.16-test2",
      skills: {
        "demo-skill": {
          files: [
            { path: "skills/demo-skill/SKILL.md", install_path: "SKILL.md", sha256: sha256Hex(f1v2) },
          ],
        },
      },
    };
    const r2 = await syncKbSkills({ base, targets: [targetDir] });
    assert.equal(r2.totalChanged, 2); // 1 updated + 1 deleted
    assert.equal(fs.existsSync(path.join(targetDir, "demo-skill", "old.txt")), false);
    assert.equal(fs.existsSync(path.join(targetDir, "demo-skill", "keep.txt")), true);

    // 4. Unmarked non-empty dir is skipped without --yes, overwritten with --yes
    const targetDir2 = path.join(tmpDir, "skills2");
    fs.mkdirSync(path.join(targetDir2, "demo-skill"), { recursive: true });
    fs.writeFileSync(path.join(targetDir2, "demo-skill", "SKILL.md"), "custom", "utf8");
    const rSkip = await syncKbSkills({ base, targets: [targetDir2] });
    assert.deepEqual(rSkip.statuses, ["skipped"]);
    assert.equal(fs.readFileSync(path.join(targetDir2, "demo-skill", "SKILL.md"), "utf8"), "custom");
    const rYes = await syncKbSkills({ base, targets: [targetDir2], yes: true });
    assert.deepEqual(rYes.statuses, ["updated"]);
    assert.equal(fs.readFileSync(path.join(targetDir2, "demo-skill", "SKILL.md"), "utf8"), f1v2.toString("utf8"));

    console.log("sync_sop.mjs self-test PASSED");
  } finally {
    if (server) await new Promise((resolve) => server.close(resolve));
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

const arg = process.argv[2];
const rest = process.argv.slice(3);
if (arg === "--worker") await runWorker();
else if (arg === "--force") await runForce(rest);
else if (arg === "--check-kb") await runCheckKb(rest);
else if (arg === "--self-test") await runSelfTest();
else runHook();
