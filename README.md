# projectxyy-combat

《逍遥游 / 凡尘劫》ProjectXYY 策划侧**战斗与人文叙事 SOP**（Antigravity 插件，内置 GitHub 自动同步）：
- **战斗内容制作与交付**（`projectxyy-combat-sop`）：十条铁律、技能新建/拆分、行为树、Timeline/TimeAction、GE/Buff/Tag、Excel zip/XML 手术、Mac 原生导表、Unity MCP（`tz-unity`）与 Perforce 交付校验；
- **人文台词、起名与主创修真文风**（`chi-wentao-narrative-style`）：所有人文类台词（战斗台词/战斗叙事合集/对白/OS/画外音）、起名工作（技能/功法/法宝/人物/怪物/地点等）、物品短注、书信/玉简/手札/剧本及白名单去 AI 修订规范；
- **凡尘劫·叙事知识库只读接入**：内置 `http://192.168.20.246:8080` 访客只读检索配置（`/api/tree`、`/api/search`、`/api/file`、`/api/download`）。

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
   - 确认 `<pluginDir>/plugin.json`、`rules/AGENTS.md`、`hooks.json`、`skills/projectxyy-combat-sop/SKILL.md`、`skills/chi-wentao-narrative-style/SKILL.md` 均存在；
   - 运行 `node <pluginDir>/scripts/sync_sop.mjs --self-test` 确认输出 `PASSED`。
4. **回报用户**：
   - 附上 `[projectxyy-combat](customization://projectxyy-combat)` 链接，告知用户插件已就绪（新开会话生效，后续由内置 `SessionStart` 钩子每 30 分钟后台静默拉取最新 SOP，本地有未提交改动时不会覆盖）。

---

## 日常使用与持续迭代

- **自动同步**：内置 `hooks.json`（`SessionStart`），30 分钟节流 + 后台 `git pull --ff-only`，不阻塞启动、断网静默跳过、本地有未提交改动时不覆盖。
- **立即强制同步**：跟 Agent 说「同步一下战斗 SOP」，或运行 `node <pluginDir>/scripts/sync_sop.mjs --force`。
- **迭代分发**：修改 `rules/AGENTS.md`、`skills/` 或 `scripts/` 后，在插件目录 `git commit && git push`，其他人的环境会自动拉取更新。
