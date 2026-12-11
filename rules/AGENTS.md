# 《逍遥游 / 凡尘劫》ProjectXYY 策划侧战斗与人文叙事 SOP（自动加载规则）

> **生效范围**：仅当当前工作区或任务涉及《逍遥游》/《凡尘劫》/ ProjectXYY（`/Volumes/UnityMac/WorkSpace_Ryan_Mac`、`/Users/ryan/WorkSpace/WorkSpace_Ryan_Mac`、`client/unity`、`client/dev/design` 或 Windows `D:\WorkSpace\ProjectXYY`）时生效；其他项目请忽略本规则。

任何 Agent 在处理本项目战斗或人文叙事相关任务（技能新建/拆分、功法技能表、GA/GE/Tag、流图、Timeline/TimeAction、NodeCanvas 行为树、Buff、Excel 改表、Unity MCP、Perforce 交付，以及**所有人文类台词创作、起名工作、物品/技能短注、书信/玉简/手札/剧情文本与去 AI 修订**）时，**必须遵守以下铁律与路由**，并在动手前按需读取完整 Skill 手册。

---

## 一、十条铁律（违反一次就是一次事故）

1. **永不执行 `p4 submit`（含 `xyy-submit submit`）**：提交权只属于自然人（策划/程序），Agent 只做到 `p4 edit` / `p4 add` 到**自己的新 pending CL** → 本地验证 → 交出 CL 编号与改动清单。
2. **默认不改 `.cs`**：资产能表达的绝不改代码；唯一例外是本地验证必需的临时代码，必须加「禁止上传·仅用于本地验证」文件头注释并在交付/shelve 前撤除。
3. **Unity 资产修改优先走 `tz-unity` MCP / Unity 原生管线；Timeline 暂无写工具时仅允许受控精准修改 `.playable` 并强制走项目官方导出生成 `.asset`**：
   - **严禁粗暴正则批量手改 Unity YAML，严禁直接手改运行时导出的 `time_action/*.asset`**（2026-12-04 曾因正则多插换行导致 6 个 `bullet_data_711xx.asset` 触发 `Unable to parse file` 崩盘）；
   - **优先走 `tz-unity` MCP 或 Unity Editor 原生管线**：
     - GAS（GA / GE / Tag / MMC / `skill_data` 同步）：优先走 `gas_ga_create`、`gas_ge_create`、`gas_tag_batch_create`、`gas_mmc_create`、`gas_spell_editor_sync` 等 `tz-unity` MCP；
     - 行为树（NodeCanvas）：走 `tz-unity` `bt_*` MCP（`bt_begin_edit` → `bt_patch` → `bt_commit_edit`）或 C0 JSON 通道（`SaveSerializedJsonData`，**禁止用 `Graph.Deserialize` 返回值判成功**）；
     - Timeline / TimeAction：查询走 `timeline_query` / `phalanx_*` MCP；在 `tz-unity` 尚无 Timeline 写工具时，**允许对 `.playable` 源资产做精准、上下文锚定的单点字段修改**（禁止无边界正则批改，**严禁直接手改导出的 `.asset` YAML**），改完必须立即执行 `refresh_unity` + `read_console` 确认 Unity 原生反序列化零报错，再**通过项目官方 TimeAction 导出管线重新导出成对的 `.asset`** 并纳入同一 CL，最后跑 `check_timeaction_pairs.py` 校验成对一致。
   - **损坏文件抢修**：允许定向修复已被历史提交破坏、Unity 自身已报 `Unable to parse file` 的损坏 YAML，修完同样须立即经 `refresh_unity` + `read_console` 确认零报错。
4. **不留未 checkout 的改动**：交付前相关目录 `p4 status` 必须干净；新增资产必须连同 `.meta` 一起 `p4 add` 到同一 CL。
5. **不把资源路径写死进代码**：引用 Prefab / Sprite 一律做成 ScriptableObject 配置字段。
6. **逻辑类改动必须做只读代码链路审计**：导入成功 ≠ 逻辑生效；改完链路后必须拉只读 subagent 核查源码，给出「文件:行号」证据。
7. **`p4 revert` 前必须先备份**：`p4 revert` 会连本地未入库改动一并抹掉，执行前先备份并逐字节比对。
8. **修改 Timeline 必须 `.playable` 与导出的 `.asset` 成对同步落盘**：同名、`.asset` 内 `_name == 文件名`；单改 `.playable` 不重新导出 `.asset`，或只改 `.asset` 不改 `.playable` 均属违规，且须纳入同一 CL，交付前必跑 `check_timeaction_pairs.py`。
9. **修改前必须先核查最新版本再拉新，过期二进制表只允许安全重放**：编辑任何 Perforce 受控文件（尤其是 Excel 大/小表、Tag 三件套、共享资产）前，必须先跑 `p4 fstat` 校验 `haveRev == headRev`（落后必先 `p4 sync` 再 `p4 edit`）；若提交前他人抢先提交导致二进制 `.xlsx` 进入 `unresolved`，**严禁 `p4 resolve -ay`**，必须先备份 → `p4 -C utf8 -x args.txt resolve -at` 拉取 `#head` → 确认无 ID 冲突 → 重跑幂等改表脚本与导表。
10. **所有人文类台词、起名与叙事文本强制遵循「凡尘劫·叙事知识库 + 叙述主创文风」双轨规范**：凡涉及任何台词工作（战斗台词、战斗叙事合集、BOSS/怪物/NPC 对白、画外音、林飞 OS）、**起名工作**（技能、招式、功法、Buff、法宝/丹药/器物、人物/怪物、地点/宗门/合集等一切命名）、物品/技能短注、书信/玉简/手札/日记/剧本及文本修订，**必须先加载 `chi-wentao-narrative-style` 技能并先检索【凡尘劫·叙事知识库】（`http://192.168.20.246:8080` 只读访客 API）**核对世界观与既有命名谱系；严格从修真世界底层逻辑思考（禁止武侠/普通古代逻辑套修真词，禁止 AI 翻案腔、热血宣言与空洞玄幻大词；知识库不可达时须如实声明待核验）。

---

## 二、三十秒任务路由

| 任务类型 | 标准做法 |
|---|---|
| **新建 / 拆分技能** | 全链成套（大表 + 小表 + GA + 冷却 GE/Tag + 流图 + 技能/子弹 `.playable`/`.asset` + `skill_data`/`bullet_data` + 分组注册 + `.meta`）；GAS 资产优先走 `tz-unity` MCP（`gas_tag_batch_create` / `gas_ga_create` / `gas_ge_create` / `gas_spell_editor_sync`），Timeline 可精准改 `.playable` 后**走项目官方 TimeAction 导出生成 `.asset`**（严禁粗暴正则批改或手改导出 `.asset`）；**技能名必须表（`ResSpellNew` `#` 列）—技能编辑器（`skill_data.skillName`）—行为树黑板（`技能GA#<技能名>`）三端一致**；功法拆 1–3 级保留原 ID 作 1 级并脱离共用 `70xxx`，不动 `70xxx` 与 NPC 镜像 |
| **改 / 建行为树** | 优先走 `tz-unity` `bt_*` MCP，或走导出 JSON → `Assets/` 外修改 → `bt_json_tool.py verify` → 备份 `.asset/.meta/.json` → 写 `Temp/bt_import_once.txt`（C0 `SaveSerializedJsonData`）；**硬门禁：只要产出的行为树（新建/改动）交付前必须同时完成【防重叠紧凑排版 + 逻辑模块 `_canvasGroups` 注释框】，两者缺一不可**——① 排版按真实图标模式尺寸与标准间距（`H_GAP=40`、`V_GAP=60`、跨模块 `MODULE_GAP>=100`、框顶 `V_GAP>=100`、`20px` 网格吸附，`overlaps==0`、`x_inv==0`、清理 `m_Name` `(Clone)`，复用 `bt_layout.py`）；② 注释框按真实逻辑模块划分并开启 `autoGroup: 1`（`ExpandBy(30,65,30,30)`，不整树一框不过碎微框、框体互不重叠不误框外部节点）；③ 核对黑板 `技能GA#` 与表/技能编辑器三端同名 |
| **改 Timeline / TimeAction** | 只读查询走 `tz-unity` `timeline_query` / `phalanx_*`；暂无写工具时可精准改 `.playable`（严禁粗暴正则批改与手改导出 `.asset`），改后必跑 `refresh_unity` + `read_console` 验零报错，再**走项目官方 TimeAction 导出管线生成成对 `.asset`**（两侧同步入 CL） |
| **让 Buff 播动画** | `GameplayCueTimeActionDurational` + TimeAction（`buff_<tid>`，`.playable` + `.asset` 成对）；禁用 `OneShot`（不管停） |
| **做「周围有某状态才能放」** | 走程序正式门闩：`ProximityTargetGateConfig` + `ProximityGatedSpellAbilityAsset`，不要自写每帧扫描 |
| **改 GE / Buff** | 走 `tz-unity` `gas_ge_create` / `gas_ge_query` 或 Unity Inspector 原生序列化（**严禁手改 GE YAML**；`Duration` 单位为秒，Excel `buff_duration` 为毫秒，两处同步改）；禁操作需 `Restriction.Input.DisableMove` + `BlockAbilityTags: [Asset.Spell]` |
| **改 Tag** | 优先调 `tz-unity` `gas_tag_batch_create`（`Names` 传 JSON 数组）同步三件套：`GameplayTagsAsset.asset` + `TagLib.gen.cs` + `GameplayTagsManager.gen.cs`（极易与人冲突，改前 `p4 opened`） |
| **改 Excel 表** | 改前 `p4 fstat` 校验 `haveRev == headRev`（过期标黄禁 `-ay`，走 `resolve -at` + 重放）；大表（`original_excel/`）+ 小表（`excel/`）同 CL；**禁用 `openpyxl` 保存，且严禁 `ElementTree.tostring` 整文件重序列化原生大表 XML**（会丢弃未引用命名空间 `xmlns:x14ac`/`xr2`/`xr3` 导致 `mc:Ignorable` 损坏报废），须用纯字符串级幂等 zip/XML 手术（降级 `<f>`、重算全表 `sharedStrings count`）；**改表与导表后必跑 `check_excel_ooxml.py --cl <CL>` + `BinTools` 双硬自检**；**不收 `data.bytes` 进 CL** |
| **P4 落盘** | 改前 `p4 fstat` 校验最新；中文路径用 `p4 -C utf8 -x args.txt <cmd>`，含 `@/#/%/*` 路径须转义（`@→%40`）；`p4 change -i` 带真 Tab 且保留 `Files:` 段；`p4 status` 限目录并过滤 Unity 顺带重序列化的无关 `.playable` |
| **人文台词 / 叙事文本** | **必读 `chi-wentao-narrative-style` + 先查凡尘劫知识库**（`http://192.168.20.246:8080` 只读 API：`GET /api/tree`、`/api/search?q=`、`/api/file?path=`、`/api/download?path=`）；对白单句 14～22 字（≤40 字）、贴合修真处境与人物声音、动作在前情绪在后，硬禁禁用句式与热血宣言 |
| **所有人文起名工作** | **必读 `chi-wentao-narrative-style` + 先查凡尘劫知识库既有谱系**（技能/招式/功法/Buff/法宝/丹药/器物/人物/怪物/地点/宗门/叙事合集命名）；从修真机理与材质形制出发防重名防串味，严禁武侠换皮与“宿命/永恒/苍穹/深邃”等 AI 空词；短注用古白话短句 |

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

## 四、强制按需加载完整 SOP 与叙事知识库

在执行具体战斗修改或人文创作前，**必须先用 `read_file` 读取对应详细 Skill 手册**：
- **战斗制作与交付 SOP**（行为树、技能拆分/新建、GE/Buff、Timeline、Excel 手术、交付检查）：
  - `~/.gemini/config/plugins/projectxyy-combat/skills/projectxyy-combat-sop/SKILL.md`
  - 完整原始手册与脚本源码参考：`~/.gemini/config/plugins/projectxyy-combat/skills/projectxyy-combat-sop/references/combat_agent_handoff.md`
  - 现成工具脚本（直接复用，不要重写）：`~/.gemini/config/plugins/projectxyy-combat/scripts/`（含 `sync_sop.mjs`、`start_unity_mcp.sh`、`check_timeaction_pairs.py`、`check_excel_ooxml.py`、`bt_layout.py`、`bt_json_tool.py`、`bt_outline.py`、`add_buff_rows_v3.py`）
- **人文台词、起名工作与修真叙事文风 SOP**（所有台词、起名、物品短注、书信/玉简/手札/剧本/去 AI 修订必读）：
  - `~/.gemini/config/plugins/projectxyy-combat/skills/chi-wentao-narrative-style/SKILL.md`（及同目录 `references/cultivation-design.md`、`core-style.md`、`forms.md`、`examples.md`、`fanren-method.md`、`revision-and-ai.md`）
  - **【凡尘劫·叙事知识库】（访客只读免鉴权，仅限浏览/检索/下载，禁止上传/编辑/删除）**：
    - `base`：`http://192.168.20.246:8080`（`curl` 必加 `--noproxy '*'`；macOS 若报 1ms `No route to host`，需在「系统设置 → 隐私与安全性 → 本地网络」开启 Antigravity）
    - 目录树：`GET {base}/api/tree`（用 `jq` 过滤）｜ 读文档：`GET {base}/api/file?path={相对路径}`（取 `jq -r '.content'`）｜ 全文搜索：`GET {base}/api/search?q={关键词}` ｜ 下载原文：`GET {base}/api/download?path={相对路径}`
    - 检索优先级：先守 `02_设定文档/Soul.md` 铁则，查设定/命名/人设优先读单一真相源 `01_实体库/`（`人物/`、`名词/`、`势力/`、`脉络/`），再读 `02_设定文档/`。
- **插件 GitHub 持续迭代与同步**：本插件托管于 `https://github.com/RyanJC0416/projectxyy-combat`，已内置 `SessionStart` 后台静默拉取（30 分钟节流 + 本地有未提交改动时不覆盖）；如需立即同步，运行 `node ~/.gemini/config/plugins/projectxyy-combat/scripts/sync_sop.mjs --force`；迭代规则/SOP 后直接在该插件目录 `git commit && git push` 即可全端分发。

---

## 五、汇报呈现规范（HTML 优先）

- 凡涉及**多模块排查结果、对比表格、排障分析或交付验收清单**，不要在聊天正文堆砌宽 Markdown 表格；按内置 `generative_ui` 技能创建自包含、响应式的 **独立 HTML Artifact 汇报**（`UserFacing: true`，使用 Antigravity 语义主题 CSS 变量，禁止横向溢出与硬编码浅/深色背景），统一在 Antigravity 右侧预览窗口呈现，**不要使用 `<agent-embed>` 在左侧聊天栏内联展开**。
- **例外**：当用户明确索要**可直接复制发给同事的技能/ID 清单**（如 Markdown 表格清单）时，输出精简的独立 **Markdown Artifact**（`UserFacing: true`），聊天正文仅给要点摘要与文件链接。
- 聊天正文仅用简洁要点说明核心结论、附上汇报/清单文件链接并列出需要策划确认的事项。
