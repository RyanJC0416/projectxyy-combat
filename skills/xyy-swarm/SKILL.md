---
name: xyy-swarm
description: ProjectXYY 按需部门编排与 /swarm 作战技能（默认非常态加载，严禁在日常对话中主动启用）。仅当用户明确要求「用 swarm 部门」「拉起部门」「按部门协作」或输入 /xyy-swarm、/swarm 时加载；支持双轨按需拉起 7 个专注部门（轨 A：用 define_subagent 动态拉起带完整 MCP 的部门子代理；轨 B：原生 /swarm 消息板），共用 ~/.gemini/projectxyy-studio/ 持久化记忆库并执行共享工作区写锁。
---

# ProjectXYY 按需 Swarm 部门编排工作流（`xyy-swarm`）

> **触发红线（非常态加载）**：
> - 日常单/双步任务或用户未明确要求启用部门协作时，**绝不加载本技能、绝不主动拉起任何部门 Agent 或 Swarm**。
> - 仅当用户**明确提出**需要 Swarm 部门协作（例如“拉起 swarm 部门”“按部门安排这件事”“/xyy-swarm”“/swarm ...”）时，按本技能执行。

---

## 第一步：加载总索引并精简点将

1. 用 `read_file` 读取总索引：`~/.gemini/projectxyy-studio/INDEX.md`。
2. 按本次需求只勾选真正涉及的部门（**不要每次无脑全拉 7 个**）：
   - `xyy-skill-gas`（技能与 GAS 机制部）
   - `xyy-boss-ai`（Boss 行为树与战斗流程部）
   - `xyy-numeric`（数值体系与公式表部）
   - `xyy-placement-qa`（投放审计与全流程 QA 部 —— 凡涉及重要改表/资产/AI 建议必配做只读终审）
   - `xyy-audio-narrative`（战斗音频与人文叙事部）
   - `xyy-combat-ux`（战斗机制案与视效 UX 部 —— 纯只读方案/HTML 原型）
   - `xyy-mac-toolchain`（工具链、Helper 与 Mac 适配部）

---

## 第二步：按用户入口选择执行轨（双轨共用同一份记忆库）

### 轨 A：带完整 MCP 的动态部门协作（用户未显式输入 `/swarm` 时默认首选）
适用于需要部门直接调用 `tz-unity` / `xyy-export` / `agy-fast_fast` MCP 干活的场景：
1. 读取本次涉及部门的本地前置模板：`~/.gemini/projectxyy-studio/agent-briefs/<dept-id>.md`（去掉顶部 YAML frontmatter 后作为 `SystemPrompt`）。
2. 对本次需要的每个部门调用 `define_subagent` 动态注册（**不要全注册 7 个，用几个注册几个**）：
   - `Name`: `<dept-id>`（如 `xyy-skill-gas`）
   - `Description`: 模板里的职责说明
   - `EnableWriteTools`: `xyy-placement-qa`（纯审计时）或 `xyy-combat-ux` 可按需设 `false`/`true`，其余执行部门设 `true`
   - `EnableMCPTools`: `true`（直接继承 `tz-unity` / `xyy-export` / `agy-fast_fast`）
   - `SystemPrompt`: 对应 `agent-briefs/<dept-id>.md` 正文
3. 调用 `invoke_subagent(TypeName="<dept-id>", Model="inherit", Workspace="inherit", ...)` 派单，并在 Prompt 中明确写锁范围与交付标准。

### 轨 B：原生 `/swarm` 可视化群聊（仅当用户显式输入 `/swarm` 时使用）
> **硬红线**：未见用户显式输入 `/swarm` 或当前会话无活跃 Swarm 时，**严禁调用 `swarm` 工具**。

1. 先读 `~/.gemini/projectxyy-studio/swarm-playbook.md`。
2. 强制所有 Unity/策划表 Worker 使用 `workspace: "inherit"`（Perforce 巨型工程禁 `share`/`branch`）。
3. 按 `swarm-playbook.md` §三模板装配每个 Worker 的 `brief`，**必须显式注入**：
   - 对应 `departments/<dept-id>/MEMORY.md` 绝对路径与 SOP 路径；
   - CLI 替代工具链（`agy-fast --cli`、`~/.local/bin/xyy-export`、`~/.local/bin/xyy-submit info`、门禁三脚本、`bt_layout.py`、知识库 `curl --noproxy '*'`）；
   - 明确约定：`tz-unity` MCP 写操作（`gas_*`/`bt_*`/`refresh_unity`/`read_console`）由拥有完整 MCP 的 **Coordinator 在 Board 上接单代理执行**。

---

## 第三步：共享工作区写锁与统一收口（双轨通用铁律）

- **可安全并行**：只读调研/审计（`xyy-placement-qa`、`xyy-combat-ux`）、文本草拟（`xyy-audio-narrative`）、改 iCloud `MacGPUSafeGuardOnUnity` 源码（`xyy-mac-toolchain`）。
- **严格串行（总控持锁）**：
  1. 同一张 `.xlsx` 大/小表（如先 `xyy-skill-gas` 建行 → 释锁 → 再 `xyy-numeric` 校 22 公式列）；
  2. `GameplayTags` 三件套、`narrative_config.asset`、同一棵 NodeCanvas 行为树或同一对 `.playable`/`.asset`；
  3. 全部写入完成后，由主控统一执行 `refresh_unity` + `read_console`、`xyy-export` / `BinTools`、三硬门禁（`check_excel_ooxml.py` + `check_excel_p4_diff.py` + `check_timeaction_pairs.py`）与 Pending CL 归集（**永不 `p4 submit`、不收 `data.bytes`**）。

---

## 第四步：收尾记忆回写

每次部门完成实质任务且产生了**新 Ryan 拍板原则、新 ID 段/表变更、新可复发踩坑或关键待办闭环**时，督促对应部门将其增量回写至 `~/.gemini/projectxyy-studio/departments/<dept-id>/MEMORY.md`（控 ≤180 行，严禁逐日流水账）；若跨部门口径受影响，同步更新 `INDEX.md`。
