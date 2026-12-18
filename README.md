# projectxyy-combat

《逍遥游 / 凡尘劫》ProjectXYY 策划侧**战斗与人文叙事 SOP**（Antigravity 插件，内置 GitHub 自动同步）：
- **战斗内容制作与交付**（`projectxyy-combat-sop`）：十条铁律、技能新建/拆分、行为树、Timeline/TimeAction、GE/Buff/Tag、Excel zip/XML 手术、Mac 原生导表、Excel OOXML + P4 基准语义 Diff 防误删门禁、Unity MCP（`tz-unity`）与 Perforce 交付校验；
- **人文台词、起名与凡尘劫叙事规范（项目铁则第 13 条）**：战斗台词与起名专项细则、`http://192.168.20.246:8080` 知识库只读检索实战，并由 `sync_sop.mjs` 自动从知识库校验 SHA256 同步三套官方文风 skill（`chi-wentao-narrative-style`、`fanren-style`、`lieflat-less-ai-tone`）至全局 `~/.gemini/config/skills/`（及已存在的 CodeBuddy/WorkBuddy 目录），不污染插件 Git 仓库。

## 快速安装（直接发给你的 Agent）

把下面这句话复制发给 Antigravity Agent 即可自动完成安装与校验：

> 帮我安装这个 Antigravity 插件：https://github.com/RyanJC0416/projectxyy-combat

---

## For Agents（自动安装与升级指令）

当用户让你安装或更新本插件时，请按以下步骤执行（macOS / Windows 通用）：

1. **确定插件目录**：
   - macOS / Linux：`~/.gemini/config/plugins/projectxyy-combat`
   - Windows：`%USERPROFILE%\.gemini\config\plugins\projectxyy-combat`
2. **幂等拉取 / 克隆**：
   - 若目录**不存在**：执行 `git clone https://github.com/RyanJC0416/projectxyy-combat.git <pluginDir>`。
   - 若目录**已存在且包含 `.git`**：执行 `node <pluginDir>/scripts/sync_sop.mjs --force`（若提示本地有未提交改动，先询问用户，不要强覆盖）。
   - 若目录**已存在但不是 git 仓库**（旧手工版本）：先备份重命名为 `<pluginDir>.bak.<timestamp>`，再执行 `git clone`。
3. **验证就绪**：
   - 确认 `<pluginDir>/plugin.json`、`rules/AGENTS.md`、`hooks.json`、`skills/projectxyy-combat-sop/SKILL.md` 均存在；
   - 运行 `node <pluginDir>/scripts/sync_sop.mjs --force`（内网环境下将同步拉取三套凡尘劫官方文风 skill 到全局 `~/.gemini/config/skills/`）；
   - 运行 `node <pluginDir>/scripts/sync_sop.mjs --self-test` 确认输出 `PASSED`。
4. **回报用户**：
   - 附上 `[projectxyy-combat](customization://projectxyy-combat)` 链接，告知用户插件与知识库文风 skill 已就绪（新开会话生效，后续由内置 `SessionStart` 钩子每 30 分钟后台静默同步 GitHub SOP 与知识库文风 skill，本地 Git 有未提交改动时不会覆盖插件仓库）。

---

## 日常使用与持续迭代

- **双路自动同步**：内置 `hooks.json`（`SessionStart`），30 分钟节流 + 后台同时执行：① `git pull --ff-only`（不阻塞启动、断网静默跳过、本地有未提交改动时不覆盖）；② 内网校验 SHA256 同步知识库三套文风 skill 到全局 `~/.gemini/config/skills/`（及已存在的 `~/.codebuddy/skills/`、`~/.workbuddy/skills/`）。
- **立即强制同步 / 检查文风版本**：
  - 全部同步：`node <pluginDir>/scripts/sync_sop.mjs --force`
  - 长会话动笔前仅核查文风 skill 版本：`node <pluginDir>/scripts/sync_sop.mjs --check-kb`
- **迭代分发**：修改 `rules/AGENTS.md`、`skills/` 或 `scripts/` 后，在插件目录 `git commit && git push`，其他人的环境会自动拉取更新；三套官方文风 skill 由叙事知识库直接托管分发，无需重复提交到本仓库。
