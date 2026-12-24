---
name: xyy-swarm
description: ProjectXYY 按需部门编排与 /swarm 作战技能（默认非常态加载，严禁在日常对话中主动启用）。仅当用户明确要求「用 swarm 部门」「拉起部门」「按部门协作」或输入 /xyy-swarm、/swarm 时加载；支持双轨按需拉起 7 个专注部门（轨 A：用 define_subagent 动态拉起带完整 MCP 的部门子代理；轨 B：原生 /swarm 消息板），共用 ~/.gemini/projectxyy-studio/ 持久化记忆库并执行共享工作区写锁。
---

# ProjectXYY 按需 Swarm 部门编排工作流（`xyy-swarm`）

> **触发红线（非常态加载）**：
> - 日常单/双步任务或用户未明确要求启用部门协作时，**绝不加载本技能、绝不主动拉起任何部门 Agent 或 Swarm**。
> - 仅当用户**明确提出**需要 Swarm 部门协作（例如“拉起 swarm 部门”“按部门安排这件事”“/xyy-swarm”“/swarm ...”）时，按本技能执行。

---

## 第零步：首次冷启动初始化（仅在尚无部门时执行一次）

拉起部门前，先检查本机 `~/.gemini/projectxyy-studio/INDEX.md` 以及 `~/.gemini/projectxyy-studio/departments/*/MEMORY.md` 是否已存在：
- **已存在部门记忆库**：**直接跳过本步**，进入第一步按需点将。
- **不存在（无部门，例如新机器或首次使用）**：先执行一次性冷启动初始化，再继续处理本次需求：
  1. **全量扫描当前工作区历史对话**：
     ```bash
     python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/scan_convs.py \
       --max-turns 20 \
       --out-dir /tmp/xyy_mem_init
     ```
     （优先通过 `$ANTIGRAVITY_PROJECT_ID` 拉取，降级读本地 SQLite 并自动匹配当前工作区目录名，跨 Mac/Windows 通用；如工作区存在 `.workbuddy/memory/MEMORY.md` 一并纳入参考。）
  2. **按真实内容重拆专注部门**：阅读 `/tmp/xyy_mem_init/unitymac_conv_digest.md`，**严禁盲按对话标题或 Pin 分组**——将同源分叉或混杂主题的长对话按日期/专题拆开，按「职责单一、工具链一致、零重叠」聚类出专注部门（ProjectXYY 典型参考 7 部门：`xyy-skill-gas` / `xyy-boss-ai` / `xyy-numeric` / `xyy-placement-qa` / `xyy-audio-narrative` / `xyy-combat-ux` / `xyy-mac-toolchain`，若当前机器仅有其中部分领域记录，只建真实存在的部门）。
  3. **并行蒸馏持久化记忆与前置卡**：为每个部门并行蒸馏（过滤旧盘符与已关闭 CL 流水账，做跨部门口径对齐）并写入本机 `~/.gemini/projectxyy-studio/`（**严格隔离于 Perforce 与 Git 仓库之外**）：
     - `departments/<dept-id>/MEMORY.md`（≤180 行：职责边界 / 拍板红线 / 资产表工具坐标 / 避坑清单 / 当前基线待办 / 回写约定）
     - `agent-briefs/<dept-id>.md`（8~12 行前置摘要卡 + 4 步工作流）
     - `INDEX.md`（部门注册表 + 共享工作区写锁矩阵 + 跨部门口径对齐记录）
     - `swarm-playbook.md`（原生 `/swarm` Roster、CLI 替代链与 Worker Brief 模板）
  4. 初始化落盘完成后，立刻续接第一步处理用户本次需求（之后所有会话都将跳过第零步）。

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
   - CLI / HTTP 替代工具链（`agy-fast --cli`、`~/.local/bin/xyy-export`、`~/.local/bin/xyy-submit info`、门禁三脚本、`bt_layout.py`、知识库 `curl --noproxy '*'`、`xyy_unity_mcp.py doctor --json`）；
   - **本地 HTTP MCP 直调闭环**：当本机 `McpServer (0.3.0-mac-ai)` 在线（`GET http://127.0.0.1:47124/health` 返回 `unity_connected: true`）时，**Worker 在拿到 Coordinator 写锁后直接通过 `POST http://127.0.0.1:47124/mcp` 或 `xyy_unity_mcp.py` 自主完成 `bt_*`/`gas_*`/`timeline_export`/`mcp_verify_refresh`/`batch_execute` 全闭环**；仅当该 HTTP 端口不可用或需桌面 `cua-driver` 操控时才回退由 Coordinator 代理。

---

## 活跃 Swarm 期间 Coordinator 纯调度红线（Dispatcher-Only，抗 `/compact`）

> 与 `rules/AGENTS.md` 第 11 条铁律 100% 对齐；`/compact` 上下文压缩后依然持续生效。

1. **双态严格区分**：无活跃 Swarm 时保持默认非常态加载红线，绝不擅自拉起 Swarm；**一旦当前会话已存在活跃 Swarm**，Coordinator 自动锁定为 **Dispatcher-Only（纯调度与终审模式）**。
2. **一律按归口派单（禁止主控下场编辑）**：
   - 行为树 → `@boss-ai`；技能/GA/GE/Timeline → `@skill-gas`；数值/公式表 → `@numeric`；`XYY_Mac_Helper`/MCP/脚本/编译排障/插件规则 → `@toolchain`；台词/起名/音频 → `@audio-narr`；机制案/原型 → `@combat-ux`；只读代码链路审计/门禁验收 → `@qa-verifier`。
3. **主控仅保留 4 项本职**：
   - ① 最多 1 次只读查错/看状态用于精准路由；
   - ② 拆单派发、写锁裁决与多部门并行编排；
   - ③ 仅宿主可见/独占动作（`cua-driver` 桌面操控、向用户提问/对齐决策、维护 Swarm `plan.json`）；
   - ④ 对部门结果把关汇总。
4. **写前硬门禁**：活跃 Swarm 状态下，主控在调用任何业务资产/表/工具源码编辑工具前必须先自检——只要目标归属 7 部门之一且用户未明确点名“主控亲自改”，**必须停手改派对应 `@<dept>`**。

---

## 第三步：共享工作区写锁与统一收口（双轨通用铁律）

- **可安全并行**：只读调研/审计（`xyy-placement-qa`、`xyy-combat-ux`）、文本草拟（`xyy-audio-narrative`）、改 iCloud `MacGPUSafeGuardOnUnity` 源码（`xyy-mac-toolchain`）。
- **严格串行（总控持锁）**：
  1. 同一张 `.xlsx` 大/小表（如先 `xyy-skill-gas` 建行 → 释锁 → 再 `xyy-numeric` 校 22 公式列）；
  2. `GameplayTags` 三件套、`narrative_config.asset`、同一棵 NodeCanvas 行为树或同一对 `.playable`/`.asset`；
  3. 全部写入完成后，由持锁 Worker 或主控按门禁完成 `mcp_verify_refresh` / `refresh_unity` + `read_console`、`xyy-export` / `BinTools`、三硬门禁（`check_excel_ooxml.py` + `check_excel_p4_diff.py` + `check_timeaction_pairs.py`）与 Pending CL 归集，并由 `@qa-verifier` 独立终审（**永不 `p4 submit`、不收 `data.bytes`**）。

---

## 第四步：收尾记忆回写

每次部门完成实质任务且产生了**新 Ryan 拍板原则、新 ID 段/表变更、新可复发踩坑或关键待办闭环**时，督促对应部门将其增量回写至 `~/.gemini/projectxyy-studio/departments/<dept-id>/MEMORY.md`（控 ≤180 行，严禁逐日流水账）；若跨部门口径受影响，同步更新 `INDEX.md`。
