# 《逍遥游》ProjectXYY 策划侧战斗 SOP（自动加载规则）

> **生效范围**：仅当当前工作区或任务涉及《逍遥游》/ ProjectXYY（`/Volumes/UnityMac/WorkSpace_Ryan_Mac`、`client/unity`、`client/dev/design` 或 Windows `D:\WorkSpace\ProjectXYY`）时生效；其他项目请忽略本规则。

任何 Agent 在处理本项目战斗相关任务（技能新建/拆分、功法技能表、GA/GE/Tag、流图、Timeline/TimeAction、NodeCanvas 行为树、Buff、Excel 改表、Unity MCP 或 Perforce 交付）时，**必须遵守以下铁律与路由**，并在动手修改前按需读取完整 Skill 手册。

---

## 一、九条铁律（违反一次就是一次事故）

1. **永不执行 `p4 submit`（含 `xyy-submit submit`）**：提交权只属于自然人（策划/程序），Agent 只做到 `p4 edit` / `p4 add` 到**自己的新 pending CL** → 本地验证 → 交出 CL 编号与改动清单。
2. **默认不改 `.cs`**：资产能表达的绝不改代码；唯一例外是本地验证必需的临时代码，必须加「禁止上传·仅用于本地验证」文件头注释并在交付/shelve 前撤除。
3. **严禁手改/正则改任何 Unity YAML（`.asset` / `.playable`），统一走 `tz-unity` MCP 或 Unity 原生序列化落盘**：
   - **所有 Unity 资产（Timeline `.playable` / TimeAction `.asset`、GA/GE/Tag/MMC、流图、NodeCanvas 行为树、`skill_data`/`bullet_data`、分组索引等）一律禁止直接文本/正则手术修改 YAML**；
   - **必须走 `tz-unity` MCP 或 Unity Editor 原生管线**：
     - GAS（GA / GE / Tag / MMC / `skill_data` 同步）：走 `gas_ga_create`、`gas_ge_create`、`gas_tag_batch_create`、`gas_mmc_create`、`gas_spell_editor_sync` 等 `tz-unity` MCP；
     - 行为树（NodeCanvas）：走 `tz-unity` `bt_*` MCP（`bt_begin_edit` → `bt_patch` → `bt_commit_edit`）或 C0 JSON 通道（`SaveSerializedJsonData`，**禁止用 `Graph.Deserialize` 返回值判成功**）；
     - Timeline / TimeAction：查询走 `timeline_query` / `phalanx_*` MCP；**凡修改 Timeline 必须同时覆盖 `.playable` 与对应导出的 `.asset` 两侧成对同步落盘**，且必须由 Unity 编辑器原生 `SerializedObject` 与官方 TimeAction 导出管线自动生成，**严禁只改单侧，也严禁文本级修改 `.playable` 或 `.asset` 任一侧 YAML**；若当前 `tz-unity` 暂无对应写工具，须明确告知用户改为在 Unity 内操作并重新导出或先补齐 MCP 工具，**不得私自降级为 YAML 文本手术**。
   - **唯一例外**：仅用于抢修**已被历史提交破坏、Unity 自身已报 `Unable to parse file` 无法反序列化加载**的损坏 YAML 文件，且修复后必须立即经 `refresh_unity` + `read_console` 确认 Unity 原生解析零报错。
4. **不留未 checkout 的改动**：交付前相关目录 `p4 status` 必须干净；新增资产必须连同 `.meta` 一起 `p4 add` 到同一 CL。
5. **不把资源路径写死进代码**：引用 Prefab / Sprite 一律做成 ScriptableObject 配置字段。
6. **逻辑类改动必须做只读代码链路审计**：导入成功 ≠ 逻辑生效；改完链路后必须拉只读 subagent 核查源码，给出「文件:行号」证据。
7. **`p4 revert` 前必须先备份**：`p4 revert` 会连本地未入库改动一并抹掉，执行前先备份并逐字节比对。
8. **修改 Timeline 必须 `.playable` 与导出的 `.asset` 成对同步落盘**：同名、`.asset` 内 `_name == 文件名`；单改 `.playable` 不重新导出 `.asset`，或只改 `.asset` 不改 `.playable` 均属违规，且须纳入同一 CL，交付前必跑 `check_timeaction_pairs.py`。
9. **修改前必须先核查最新版本再拉新，过期二进制表只允许安全重放**：编辑任何 Perforce 受控文件（尤其是 Excel 大/小表、Tag 三件套、共享资产）前，必须先跑 `p4 fstat` 校验 `haveRev == headRev`（落后必先 `p4 sync` 再 `p4 edit`）；若提交前他人抢先提交导致二进制 `.xlsx` 进入 `unresolved`，**严禁 `p4 resolve -ay`**，必须先备份 → `p4 -C utf8 -x args.txt resolve -at` 拉取 `#head` → 确认无 ID 冲突 → 重跑幂等改表脚本与导表。

---

## 二、三十秒任务路由

| 任务类型 | 标准做法 |
|---|---|
| **新建 / 拆分技能** | 全链成套（大表 + 小表 + GA + 冷却 GE/Tag + 流图 + 技能/子弹 `.playable`/`.asset` + `skill_data`/`bullet_data` + 分组注册 + `.meta`）；资产创建与修改必须走 `tz-unity` MCP（`gas_tag_batch_create` / `gas_ga_create` / `gas_ge_create` / `gas_spell_editor_sync`）与 Unity 原生 TimeAction 导出，**严禁手改 YAML**；功法拆 1–3 级保留原 ID 作 1 级并脱离共用 `70xxx`，不动 `70xxx` 与 NPC 镜像 |
| **改 / 建行为树** | 优先走 `tz-unity` `bt_*` MCP，或走导出 JSON → `Assets/` 外修改 → `bt_json_tool.py verify` → 备份 `.asset/.meta/.json` → 写 `Temp/bt_import_once.txt`（C0 `SaveSerializedJsonData`） |
| **改 Timeline / TimeAction** | 只读查询走 `tz-unity` `timeline_query` / `phalanx_*`；修改必须走 Unity Editor 原生序列化与官方 TimeAction 导出管线，**同时更新 `.playable` 与导出的 `.asset`（两侧同步入 CL）**，严禁只改单侧或手改任一侧 YAML |
| **让 Buff 播动画** | `GameplayCueTimeActionDurational` + TimeAction（`buff_<tid>`，`.playable` + `.asset` 成对）；禁用 `OneShot`（不管停） |
| **做「周围有某状态才能放」** | 走程序正式门闩：`ProximityTargetGateConfig` + `ProximityGatedSpellAbilityAsset`，不要自写每帧扫描 |
| **改 GE / Buff** | 走 `tz-unity` `gas_ge_create` / `gas_ge_query` 或 Unity Inspector 原生序列化（**严禁手改 GE YAML**；`Duration` 单位为秒，Excel `buff_duration` 为毫秒，两处同步改）；禁操作需 `Restriction.Input.DisableMove` + `BlockAbilityTags: [Asset.Spell]` |
| **改 Tag** | 优先调 `tz-unity` `gas_tag_batch_create`（`Names` 传 JSON 数组）同步三件套：`GameplayTagsAsset.asset` + `TagLib.gen.cs` + `GameplayTagsManager.gen.cs`（极易与人冲突，改前 `p4 opened`） |
| **改 Excel 表** | 改前 `p4 fstat` 校验 `haveRev == headRev`（过期标黄禁 `-ay`，走 `resolve -at` + 重放）；大表（`original_excel/`）+ 小表（`excel/`）同 CL；**禁用 `openpyxl` 保存**，用幂等 zip/XML 手术（降级 `<f>`、重算全表 `sharedStrings count`）；**不收 `data.bytes` 进 CL** |
| **P4 落盘** | 改前 `p4 fstat` 校验最新；中文路径用 `p4 -C utf8 -x args.txt <cmd>`，含 `@/#/%/*` 路径须转义（`@→%40`）；`p4 change -i` 带真 Tab 且保留 `Files:` 段；`p4 status` 限目录并过滤 Unity 顺带重序列化的无关 `.playable` |

---

## 三、双平台环境坐标与 Unity MCP

- **Mac 平台兼容修复归口（重要）**：凡因 macOS 平台差异导致的工程问题修复，必须以补丁形式合入持续维护的 `XYY_Mac_Helper`（`/Users/ryan/Library/Mobile Documents/com~apple~CloudDocs/Workspace/MyProject/MacGPUSafeGuardOnUnity/Resources/patches/*.json`），由其统一纳入「Mac 适配」pending CL 托管与打包分发，**不要只在本地留散落临时脚本**。
- **Mac 工作区**：`/Volumes/UnityMac/WorkSpace_Ryan_Mac`（P4 client: `WorkSpace_Ryan_Mac`）
  - Unity 工程：`/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/unity`
  - 策划表：`/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/dev/design`
  - **Mac 工作台（`XYY_Mac_Helper` v2.14.1）**：统一单窗工作台（`⌘1` 总览/Watchdog v5、`⌘2` 导表工具、`⌘3` 提交工具 SubmitTool、`⌘4` TAPD 看板与置顶浮窗、`⌘5` Mac 适配 6 模块分组托管 5 个 Metal 脚本 + 5 组补丁包）。配套 CLI `~/.local/bin/xyy-submit` 仅限 Agent 做只读查询/预检/整理 CL，**严禁调用 `xyy-submit submit`**。
  - **Mac Unity MCP（`tz-unity`）**：`unity_mcp_macos.json` 补丁支持在 Unity `Window/UnityMCP/集成窗口` 原生拉起 `McpServer.dll`（含 `DOTNET_ROLL_FORWARD=Major` 与 `Antigravity` 部署）；兜底脚本 `~/.gemini/config/plugins/projectxyy-combat/scripts/start_unity_mcp.sh` 仅起桥接服务端，若报 `Unity Editor is not connected` 须请人在 Unity 集成窗口点连接。宿主若缓存断连错误可直接 POST `http://127.0.0.1:47124/mcp`。
  - **MCP 自动编译验收（重要）**：凡修改 Unity 资产或工程 `.cs` 后，只要 `tz-unity` 在线，Agent **必须主动调用 `refresh_unity`**（`compile: "request", wait_for_ready: true`），等 `editor_state` 返回 `is_compiling == false && ready_for_tools == true` 后再调 `read_console`（过滤 Mac 常驻 1 条 `HEU_Platform.cs` Houdini 环境报错）核对零新增报错，禁止把「切回 Unity 手动等编译」甩给用户。
  - **Mac 原生导表与双入口（重要）**：人手动走 `XYY_Mac_Helper` `⌘2` 导表工具；Agent 走 `~/.local/bin/xyy-export` CLI（**`--workspace` 必须在子命令前，`--tables-json` 传内联 JSON 字典字符串**）或 `xyy-export` MCP（`exporter_scan_tables` / `exporter_check_sync` / `exporter_export_sheets` / `exporter_run_bintools` / `exporter_verify_cl`），底层直调原生 `osx-arm64` `BinCmd`，默认只写本地 `data.bytes`、绝不把 `.bytes` 混进 CL。
- **Windows 工作区**：`D:\WorkSpace\ProjectXYY`（P4 client: `ryanji_workspace_WorkPC`，stream: `//xyy_project/dev_design`）
  - 导表工具：`client/dev/design/tools/Output_BinTools/win-x64/BinCmd.exe`（Mac 下有 `linux-x64/`，若无可由 Windows 侧或 CI 导表，不要手动提交 `data.bytes`）
  - Unity 日志：`C:\Users\<user>\AppData\Local\Unity\Editor\Editor.log`（Mac：`~/Library/Logs/Unity/Editor.log`）

---

## 四、强制按需加载完整 SOP

在执行具体战斗修改（行为树、技能拆分/新建、GE/Buff、Timeline、Excel 手术、交付检查）前，**必须先用 `read_file` 读取详细 Skill 手册**：
- `~/.gemini/config/plugins/projectxyy-combat/skills/projectxyy-combat-sop/SKILL.md`
- 完整原始手册与脚本源码参考：`~/.gemini/config/plugins/projectxyy-combat/skills/projectxyy-combat-sop/references/combat_agent_handoff.md`
- 现成工具脚本（直接复用，不要重写）：`~/.gemini/config/plugins/projectxyy-combat/scripts/`（含 `sync_sop.mjs`、`start_unity_mcp.sh`、`check_timeaction_pairs.py`、`bt_json_tool.py`、`bt_outline.py`、`add_buff_rows_v3.py`）
- **插件 GitHub 持续迭代与同步**：本插件托管于 `https://github.com/RyanJC0416/projectxyy-combat`，已内置 `SessionStart` 后台静默拉取（30 分钟节流 + 本地有未提交改动时不覆盖）；如需立即同步，运行 `node ~/.gemini/config/plugins/projectxyy-combat/scripts/sync_sop.mjs --force`；迭代规则/SOP 后直接在该插件目录 `git commit && git push` 即可全端分发。

---

## 五、汇报呈现规范（HTML 优先）

- 凡涉及**多模块排查结果、对比表格、排障分析或交付验收清单**，不要在聊天正文堆砌宽 Markdown 表格；按内置 `generative_ui` 技能创建自包含、响应式的 **独立 HTML Artifact 汇报**（`UserFacing: true`，使用 Antigravity 语义主题 CSS 变量，禁止横向溢出与硬编码浅/深色背景），统一在 Antigravity 右侧预览窗口呈现，**不要使用 `<agent-embed>` 在左侧聊天栏内联展开**。
- **例外**：当用户明确索要**可直接复制发给同事的技能/ID 清单**（如 Markdown 表格清单）时，输出精简的独立 **Markdown Artifact**（`UserFacing: true`），聊天正文仅给要点摘要与文件链接。
- 聊天正文仅用简洁要点说明核心结论、附上汇报/清单文件链接并列出需要策划确认的事项。
