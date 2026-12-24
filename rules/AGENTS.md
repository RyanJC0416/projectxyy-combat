# 《逍遥游 / 凡尘劫》ProjectXYY 策划侧战斗与人文叙事 SOP（自动加载规则）

> **生效范围**：仅当当前工作区或任务涉及《逍遥游》/《凡尘劫》/ ProjectXYY（`/Volumes/UnityMac/WorkSpace_Ryan_Mac`、`/Users/ryan/WorkSpace/WorkSpace_Ryan_Mac`、`client/unity`、`client/dev/design` 或 Windows `D:\WorkSpace\ProjectXYY`）时生效；其他项目请忽略本规则。

任何 Agent 在处理本项目战斗或人文叙事相关任务（技能新建/拆分、功法技能表、GA/GE/Tag、流图、Timeline/TimeAction、NodeCanvas 行为树、Buff、Excel 改表、Unity MCP、Perforce 交付，以及**所有人文类台词创作、起名工作、物品/技能短注、书信/玉简/手札/剧情文本与去 AI 修订**）时，**必须遵守以下铁律与路由**，并在动手前按需读取完整 Skill 手册。

---

## 一、十一条铁律（违反一次就是一次事故）

1. **永不执行 `p4 submit`（含 `xyy-submit submit`）**：提交权只属于自然人（策划/程序），Agent 只做到 `p4 edit` / `p4 add` 到**自己的新 pending CL** → 本地验证 → 交出 CL 编号与改动清单。
2. **默认不改 `.cs`**：资产能表达的绝不改代码；唯一例外是本地验证必需的临时代码，必须加「禁止上传·仅用于本地验证」文件头注释并在交付/shelve 前撤除。
3. **Unity 资产修改优先走 `tz-unity` MCP / Unity 原生管线；Timeline 暂无写工具时仅允许受控精准修改 `.playable` 并强制走项目官方导出生成 `.asset`**：
   - **严禁粗暴正则批量手改 Unity YAML，严禁直接手改运行时导出的 `time_action/*.asset`**（2026-12-04 曾因正则多插换行导致 6 个 `bullet_data_711xx.asset` 触发 `Unable to parse file` 崩盘）；
   - **优先走 `tz-unity` MCP 或 Unity Editor 原生管线**：
     - GAS（GA / GE / Tag / MMC / `skill_data` 同步）：优先走 `gas_ga_create`、`gas_ge_create`、`gas_tag_batch_create`、`gas_mmc_create`、`gas_spell_editor_sync` 等 `tz-unity` MCP；
     - 行为树（NodeCanvas）：走 `tz-unity` `bt_*` MCP（`bt_begin_edit` → `bt_patch` → `bt_commit_edit`）或 C0 JSON 通道（`SaveSerializedJsonData`，**禁止用 `Graph.Deserialize` 返回值判成功**）；
     - Timeline / TimeAction：查询走 `timeline_query` / `phalanx_*` MCP；在 `tz-unity` 尚无 Timeline 写工具时，**允许对 `.playable` 源资产做精准、上下文锚定的单点字段修改**（禁止无边界正则批改，**严禁直接手改导出的 `.asset` YAML**），改完必须立即执行 `refresh_unity` + `read_console` 确认 Unity 原生反序列化零报错，再**通过项目官方 TimeAction 导出管线重新导出成对的 `.asset`** 并纳入同一 CL，最后跑 `check_timeaction_pairs.py` 校验成对一致。
     - **官方导出防崩溃硬红线（2026-12-23 实证 + 引擎程序确认）**：**严禁在 `[DidReloadScripts]` 或 Domain Reload（`[InitializeOnLoad]` 静态构造体同步路径）内调用 `EdSpellTimelineExportUtil.ExportTimelines`、`MonsterDataExporter.Export`、`AssetDatabase.SaveAssets/Refresh`**（会诱发嵌套域重载，叠加 Unity `2022.3.62f2c1` 退 Play Mode 残留 `AsyncInstantiateOperation` 直接 `SIGSEGV 0x10` 崩溃）；**退 Play Mode 后勿紧接着修改/投放 `.cs` 触发域重载**。Agent 需经一次性脚本走官方导出生成 `.asset` 时，必须走 **`EditorApplication.delayCall`**（显式避开 `isCompiling || isUpdating || isPlayingOrWillChangePlaymode` 帧）+ **`SessionState` 与 `Temp/` 触发文件双重一次性守卫** + `show_tip: false`，导完立刻删除临时 `.cs/.meta/Temp/` 并执行 `refresh_unity` + `read_console` 验收零残留与零报错（复用模板见 SOP §1.5）。
   - **损坏文件抢修**：允许定向修复已被历史提交破坏、Unity 自身已报 `Unable to parse file` 的损坏 YAML，修完同样须立即经 `refresh_unity` + `read_console` 确认零报错。
4. **不留未 checkout 的改动**：交付前相关目录 `p4 status` 必须干净；新增资产必须连同 `.meta` 一起 `p4 add` 到同一 CL。
5. **不把资源路径写死进代码**：引用 Prefab / Sprite 一律做成 ScriptableObject 配置字段。
6. **逻辑类改动必须做只读代码链路审计**：导入成功 ≠ 逻辑生效；改完链路后必须拉只读 subagent 核查源码，给出「文件:行号」证据。
7. **`p4 revert` 前必须先备份**：`p4 revert` 会连本地未入库改动一并抹掉，执行前先备份并逐字节比对。
8. **修改 Timeline 必须 `.playable` 与导出的 `.asset` 成对同步落盘**：同名、`.asset` 内 `_name == 文件名`；单改 `.playable` 不重新导出 `.asset`，或只改 `.asset` 不改 `.playable` 均属违规，且须纳入同一 CL，交付前必跑 `check_timeaction_pairs.py`。
9. **修改前必须先核查最新版本再拉新，过期二进制表只允许安全重放，技能伤害表严禁直接填计算值，改表/导表后必做语义 Diff 防误删**：编辑任何 Perforce 受控文件（尤其是 Excel 大/小表、Tag 三件套、共享资产）前，必须先跑 `p4 fstat` 校验 `haveRev == headRev`（落后必先 `p4 sync` 再 `p4 edit`）；若提交前他人抢先提交导致二进制 `.xlsx` 进入 `unresolved`，**严禁 `p4 resolve -ay`**，必须先备份 → `p4 -C utf8 -x args.txt resolve -at` 拉取 `#head` → 确认无 ID 冲突 → 重跑幂等改表脚本与导表。**写 `Global_法宝战斗_技能.xlsx` 的 `伤害` 页时，绝对不允许对 22 个公式列（`B / D / G / Q / AD / AE / AZ～BO`）直接填静态值、静态校验文字或把公式降级为静态值，且所有输入列（`AO 档位 / AP 等级 / AQ CD / AV 僵直 / AT-AU-AW 段数权重`）必须实查对应 Unity `GE_CD` 与 `.playable` 资产真实填报，严禁拍脑袋填 `0` 或整数占位**。**凡改表/导表完成，必跑 `check_excel_ooxml.py --cl <CL>` + `check_excel_p4_diff.py --cl <CL> --allow-ids <本次ID>` 与 P4 基准逐格 Diff**，确认全部改动严格只服务于当次 feature（零删表、零删列/清空表头、零意外删行、零清空已有单元格、零净单元格数缩水、零越界 ID 改动、全大表零静默公式静态化、伤害页零公式缺失）；**严禁为了“消除导表/自检报错”而删除或改坏无关表内容，更禁止滥用 `--allow-wipe`/`--allow-shrink`/`--allow-delete`/`--allow-formula-drop` 绕过门禁**。
10. **所有人文类台词、起名与叙事文本强制遵循「凡尘劫叙事文本规范（项目铁则第 13 条）+ 知识库只读检索」双轨规范**：凡涉及任何台词（战斗台词、战斗叙事合集、BOSS/怪物/NPC 对白、画外音、林飞 OS）、**起名工作**（技能、招式、功法、Buff、法宝/丹药/器物、人物/怪物、地点/宗门/合集等一切命名）、物品/技能短注、书信/玉简/手札/日记/刻文、任务名与追踪文案、诗歌/小说场景/CG 剧本与分镜、人物小传与实体卡叙述段及文本修订（不论是否提风格）：
    - **先核版本再加载三套联动文风 skill**：本机全局 `~/.gemini/config/skills/` 已同步至知识库最新版的，必须先加载 `chi-wentao-narrative-style`（按需联动 `fanren-style` 与 `lieflat-less-ai-tone`），长会话动笔前用 `--check` 复核版本；若 skill 未出现在可用列表（刚装/刚更新需新开会话）、加载失败或版本不符，**直接读取知识库规范文档**（`00_总览/叙事文本规范/凡尘劫叙事文本规范.md`，长篇/场景/CG 构思读 `附录A_凡人流构思校准.md`，超约 50 字交稿前读 `附录B_去AI味白名单.md`）；**读不到规范（断连/404）须如实告知并停止，绝不凭印象生成**；
    - **冲突裁决顺序（6 级）**：本次明确指令 > `02_设定文档/Soul.md` 铁则与已确认设定 > 上游剧本或指定原文 > 规范正文（`chi-wentao-narrative-style`）> 附录 A（`fanren-style`，只管构思层）> 附录 B（`lieflat-less-ai-tone`，只管语言层）；解释性文本（排查/说明/问答）不在此列，走 `06_工具知识/_写作规范.md`；
    - **先查知识库再交终稿**：动笔前先检索【凡尘劫·叙事知识库】（`http://192.168.20.246:8080` 只读访客 API）核对世界观与既有命名谱系；严格从修真世界底层逻辑思考（禁止武侠/普通古代逻辑套修真词，禁止 AI 翻案腔、热血宣言与空洞玄幻大词）；交稿前按规范自动完成去 AI 味自检，**只交终稿、不附检查报告**（问起再说明；仅正文后按需附 `【新增设定待确认】` / `【待主创裁决】`）。
11. **常驻 Swarm 调度红线（Dispatcher-Only，抗 `/compact` 永驻）**：
    - **双态严格区分**：无活跃 Swarm 时保持非常态加载红线，严禁在日常会话中主动擅自拉起 Swarm；**一旦当前会话已存在活跃 Swarm（无论刚拉起还是 `/compact` 上下文压缩后恢复）**，Coordinator 必须自动切换并锁定为 **Dispatcher-Only（纯调度与终审模式）**；
    - **一律派单（禁止主控下场编辑）**：行为树 → `@boss-ai`；技能/GA/GE/Timeline → `@skill-gas`；数值/公式表 → `@numeric`；`XYY_Mac_Helper`/MCP/脚本/编译排障/插件规则 → `@toolchain`；台词/起名/音频 → `@audio-narr`；机制案/原型 → `@combat-ux`；只读代码链路审计/门禁验收 → `@qa-verifier`；
    - **主控仅保留 4 项本职**：① 最多 1 次只读查错/看状态用于精准路由；② 拆单派发、写锁裁决与多部门并行编排；③ 仅宿主可见/独占动作（`cua-driver` 桌面操控、向用户提问/对齐决策、维护 Swarm `plan.json`）；④ 对部门结果把关汇总；
    - **写前硬门禁**：活跃 Swarm 状态下，主控在调用任何业务资产/表/工具源码编辑工具前必须先自检——只要目标归属 7 部门之一且用户未明确点名“主控亲自改”，**必须停手改派对应 `@<dept>`**。

---

## 二、三十秒任务路由

| 任务类型 | 标准做法 |
|---|---|
| **新建 / 拆分技能** | 全链成套（大表 + 小表 + GA + 冷却 GE/Tag + 流图 + 技能/子弹 `.playable`/`.asset` + `skill_data`/`bullet_data` + 分组注册 + `.meta`）；GAS 资产优先走 `tz-unity` MCP（`gas_tag_batch_create` / `gas_ga_create` / `gas_ge_create` / `gas_spell_editor_sync`），Timeline 可精准改 `.playable` 后**走项目官方 TimeAction 导出生成 `.asset`**（严禁粗暴正则批改或手改导出 `.asset`）；**技能名必须表（`ResSpellNew` `#` 列）—技能编辑器（`skill_data.skillName`）—行为树黑板（`技能GA#<技能名>`）三端一致**；功法拆 1–3 级保留原 ID 作 1 级并脱离共用 `70xxx`，不动 `70xxx` 与 NPC 镜像 |
| **改 / 建行为树** | 优先走 `tz-unity` `bt_*` MCP，或走导出 JSON → `Assets/` 外修改 → `bt_json_tool.py verify` → 备份 `.asset/.meta/.json` → 写 `Temp/bt_import_once.txt`（C0 `SaveSerializedJsonData`）；**硬门禁：只要产出的行为树（新建/改动）交付前必须同时完成【防重叠紧凑排版 + 逻辑模块 `_canvasGroups` 注释框】，两者缺一不可**——① 排版按真实图标模式尺寸与标准间距（`H_GAP=40`、`V_GAP=60`、跨模块 `MODULE_GAP>=100`、框顶 `V_GAP>=100`、`20px` 网格吸附，`overlaps==0`、`x_inv==0`、清理 `m_Name` `(Clone)`，复用 `bt_layout.py`）；② 注释框按真实逻辑模块划分并开启 `autoGroup: 1`（`ExpandBy(30,65,30,30)`，不整树一框不过碎微框、框体互不重叠不误框外部节点）；③ 核对黑板 `技能GA#` 与表/技能编辑器三端同名 |
| **改 Timeline / TimeAction** | 只读查询走 `tz-unity` `timeline_query` / `phalanx_*`；暂无写工具时可精准改 `.playable`（严禁粗暴正则批改与手改导出 `.asset`），改后必跑 `refresh_unity` + `read_console` 验零报错，再**走项目官方导出生成成对 `.asset`**（两侧同步入 CL）。**严禁在 `[DidReloadScripts]` / Domain Reload 同步路径调 `ExportTimelines`/`SaveAssets`/`Refresh`**（且退 Play Mode 后勿紧接着改 `.cs` 触发域重载）；Agent 临时触发必走 `EditorApplication.delayCall`（避编译/更新/PlayMode）+ `SessionState` & `Temp/` 双守卫 + `show_tip: false`，导完即删 `.cs/.meta/Temp/` 并 `refresh_unity` + `read_console` 验零残留（模板见 SOP §1.5） |
| **让 Buff 播动画** | `GameplayCueTimeActionDurational` + TimeAction（`buff_<tid>`，`.playable` + `.asset` 成对）；禁用 `OneShot`（不管停） |
| **做「周围有某状态才能放」** | 走程序正式门闩：`ProximityTargetGateConfig` + `ProximityGatedSpellAbilityAsset`，不要自写每帧扫描 |
| **改 GE / Buff** | 走 `tz-unity` `gas_ge_create` / `gas_ge_query` 或 Unity Inspector 原生序列化（**严禁手改 GE YAML**；`Duration` 单位为秒，Excel `buff_duration` 为毫秒，两处同步改）；禁操作需 `Restriction.Input.DisableMove` + `BlockAbilityTags: [Asset.Spell]` |
| **运行态查玩家/对象状态** | Play Mode 下直接调 `tz-unity` `unit_runtime_state`（复用 Buff 调试工具 `I_BuffService.Diagnostics` + GAS `TZAbilitySystemComponent` + `BigworldStanceInfo`）：`action: "inspect"`（默认 `rid: "0"` 查主角，传具体 `rid` 查任意 NPC/怪物）一次拿全活跃/历史 Buff、活跃 GE、显式/父级/阻断 Tag、激活 GA 与移动姿态；不知目标 `rid` 先调 `action: "list_units"`。排查技能/闪避/飞行被意外禁用时**先查实机运行态再改 GE**，防改错资产 |
| **改 Tag** | 优先调 `tz-unity` `gas_tag_batch_create`（`Names` 传 JSON 数组）同步三件套：`GameplayTagsAsset.asset` + `TagLib.gen.cs` + `GameplayTagsManager.gen.cs`（极易与人冲突，改前 `p4 opened`） |
| **改 / 建技能伤害表（`Global_法宝战斗_技能` · `伤害` 页）** | **绝对禁止直接填值覆盖公式**（详细红线见 SOP §5.6）：① `B / D / G / Q / AD / AE / AZ～BO` 全部 22 列必须写入独立完整公式（区间 `>=$12:$1000`）+ 精确缓存 `<v>`，**严禁降级 `<f>`、严禁手写 `G/Q/B` 或静态 `BO` 文字（如 `"夹下限"`）**；② 仅改输入列且须按真实 Unity 资产取材——`AQ(CD)` 查 `GE_CDGA_S<tid>.asset` `Duration`，`AV(僵直)` 查 `skill/bullet_<tid>_tl.playable` 真实施法硬直/伤害帧（仅自动脱手法宝填 `0`，禁拍脑袋填 `0` 或 `1/2` 占位），`AP(等级)` 须匹配所属境界（炼气 1-10 / 筑基 11-20 / 金丹 21-30），蓄力多阶段拆独立 `AL=HurtId`（`AT=AU=AW=1`）；③ 优先用 `XYY_Mac_Helper` `⌘9 技能数值`（或复用其无损引擎 `skill_damage_server.py`），保存后必过 `check_excel_ooxml.py` 内置伤害页公式门禁 + `check_excel_p4_diff.py` + `BinTools` |
| **改 Excel 表** | 改前 `p4 fstat` 校验 `haveRev == headRev`（过期标黄禁 `-ay`，走 `resolve -at` + 重放）；大表（`original_excel/`）+ 小表（`excel/`）同 CL；**禁用 `openpyxl` 保存，且严禁 `ElementTree.tostring` 整文件重序列化原生大表 XML**（会丢弃未引用命名空间 `xmlns:x14ac`/`xr2`/`xr3` 导致 `mc:Ignorable` 损坏报废），须用纯字符串级幂等 zip/XML 手术（重算全表 `sharedStrings count`；**小表零公式、非公式普通大表克隆行可清理意外 `<f>`，但 `Global_法宝战斗_技能.xlsx` `伤害` 页严禁降级公式，必须保留/补齐 22 列独立公式**）；**改表与导表后必跑 `check_excel_ooxml.py --cl <CL>` + `check_excel_p4_diff.py --cl <CL> --allow-ids <本次ID>` + `BinTools` 三硬自检**（严禁为“没报错”误删/改坏表内容）；**不收 `data.bytes` 进 CL** |
| **P4 落盘** | 改前 `p4 fstat` 校验最新；中文路径用 `p4 -C utf8 -x args.txt <cmd>`，含 `@/#/%/*` 路径须转义（`@→%40`）；`p4 change -i` 带真 Tab 且保留 `Files:` 段；`p4 status` 限目录并过滤 Unity 顺带重序列化的无关 `.playable` |
| **人文台词 / 叙事文本** | **遵循项目铁则第 13 条**：优先加载最新 `chi-wentao-narrative-style`（联动 `fanren-style` + `lieflat-less-ai-tone`，长会话写前 `--check`；未加载/版本不符时直读知识库规范正文与附录 A/B，读不到即停）；先查知识库 `Soul.md` 与 `01_实体库/`；对白单句 14～22 字（≤40 字）、动作在前情绪在后，交稿前自动自检只交终稿（超 50 字跑 `check_draft.py`）；解释性文本走 `06_工具知识/_写作规范.md` |
| **所有人文起名工作** | **先查知识库既有谱系与策划表防重名防串味**（技能/招式/功法/Buff/法宝/丹药/器物/人物/怪物/地点/宗门/合集命名）；加载最新 `chi-wentao-narrative-style`（战斗起名细则见 `projectxyy-combat-sop` §7.3）；从修真机理与材质形制出发，严禁武侠换皮与 AI 空词；短注用古白话短句 |
| **按需拉起 Swarm 部门** | **默认非常态加载，严禁日常对话主动启用**；仅当用户明确提出「需要 swarm 部门 / 拉起部门 / 按部门协作」或输入 `/xyy-swarm`、`/swarm` 时，才按需加载 `xyy-swarm` 技能并读取 `~/.gemini/projectxyy-studio/INDEX.md` 动态拉起对应部门（未输 `/swarm` 时用 `define_subagent` 带满血 MCP，输 `/swarm` 时走原生消息板 + CLI/HTTP 桥接，共享工作区严格串行写锁）。**一旦会话已存在活跃 Swarm，主控锁定纯调度模式（铁律 11），按归口派单；Worker 拿到写锁后直接通过 `http://127.0.0.1:47124/mcp` 调用全部 `tz-unity` MCP 工具（不再要求主控代执行）**；增量刷新部门记忆走 `xyy-memory-sync` 技能 |

---

## 三、双平台环境坐标与 Unity MCP

- **Mac 平台兼容修复归口（重要）**：凡因 macOS 平台差异导致的工程问题修复，必须以补丁形式合入持续维护的 `XYY_Mac_Helper`（`/Users/ryan/Library/Mobile Documents/com~apple~CloudDocs/Workspace/MyProject/MacGPUSafeGuardOnUnity/Resources/patches/*.json`），由其统一纳入「Mac 适配」pending CL 托管与打包分发，**不要只在本地留散落临时脚本**。
- **Mac 工作区**：`/Volumes/UnityMac/WorkSpace_Ryan_Mac`（P4 client: `WorkSpace_Ryan_Mac`）
  - Unity 工程：`/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/unity`
  - 策划表：`/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/dev/design`
  - **Mac 工作台（`XYY_Mac_Helper`）**：统一单窗工作台（`⌘1` 总览/Watchdog v5、`⌘2` 导表工具、`⌘3` 提交工具 SubmitTool、`⌘4` TAPD 看板与置顶浮窗、`⌘5` QA 御令台、`⌘6` PSP 版本、`⌘7` 打包版、`⌘8` Mac 适配、`⌘9` 技能数值调参台）。配套 CLI `~/.local/bin/xyy-submit` 仅限 Agent 做只读查询/预检/整理 CL，**严禁调用 `xyy-submit submit`**。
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
  - 现成工具脚本（直接复用，不要重写）：`~/.gemini/config/plugins/projectxyy-combat/scripts/`（含 `sync_sop.mjs`、`start_unity_mcp.sh`、`check_timeaction_pairs.py`、`check_excel_ooxml.py`、`check_excel_p4_diff.py`、`bt_layout.py`、`bt_json_tool.py`、`bt_outline.py`、`add_buff_rows_v3.py`、`scan_convs.py`）
- **按需 Swarm 部门编排与记忆同步（默认非常态加载，仅用户明确要求时读取）**：
  - 部门编排工作流：`~/.gemini/config/plugins/projectxyy-combat/skills/xyy-swarm/SKILL.md`（按需动态拉起 7 部门，记忆库独立存于本机 `~/.gemini/projectxyy-studio/`，不入 P4 与 Git）
  - 部门记忆增量同步：`~/.gemini/config/plugins/projectxyy-combat/skills/xyy-memory-sync/SKILL.md`
- **人文台词、起名工作与修真叙事文风 SOP（铁则第 13 条）**：
  - **三套官方文风 skill（由知识库 `manifest.json` 校验 SHA256 自动同步至全局 `~/.gemini/config/skills/`，严禁手改文件）**：
    - `chi-wentao-narrative-style`（主体母本，含 A/B 两轴蒸馏、知情账本、评分审校与 `scripts/check_draft.py`）
    - `fanren-style`（子模块：长篇/完整场景/CG 构思层校准）
    - `lieflat-less-ai-tone`（子模块：超 50 字文本语言层去 AI 白名单与检测脚本）
  - **战斗台词与起名专属细则 + 知识库 `curl/jq` 实战命令**：见 `~/.gemini/config/plugins/projectxyy-combat/skills/projectxyy-combat-sop/SKILL.md` §7；
  - **【凡尘劫·叙事知识库】（访客只读免鉴权，仅限浏览/检索/下载，禁止上传/编辑/删除）**：
    - `base`：`http://192.168.20.246:8080`（`curl` 必加 `--noproxy '*'`；macOS 若报 1ms `No route to host`，需在「系统设置 → 隐私与安全性 → 本地网络」开启 Antigravity）
    - 目录树：`GET {base}/api/tree`（用 `jq` 过滤）｜ 读文档：`GET {base}/api/file?path={相对路径}`（取 `jq -r '.content'`）｜ 全文搜索：`GET {base}/api/search?q={关键词}` ｜ 下载原文：`GET {base}/api/download?path={相对路径}`
    - 在线规范与版本清单（skill 未就绪/版本不符时必读）：`00_总览/叙事文本规范/manifest.json`、`凡尘劫叙事文本规范.md`、`附录A_凡人流构思校准.md`、`附录B_去AI味白名单.md`；解释性文档规范：`06_工具知识/_写作规范.md`；
    - 检索优先级：先守 `02_设定文档/Soul.md` 铁则，查设定/命名/人设优先读单一真相源 `01_实体库/`（`人物/`、`名词/`、`势力/`、`脉络/`），再读 `02_设定文档/`。
- **插件 GitHub 与知识库双路自动同步**：本插件托管于 `https://github.com/RyanJC0416/projectxyy-combat`，内置 `SessionStart` 后台静默同步（30 分钟节流）：① 拉取最新 GitHub SOP（本地 Git 有未提交改动时跳过）；② 内网直连知识库将上述 3 套文风 skill 校验 SHA256 同步至全局 `~/.gemini/config/skills/`（及已存在的 `~/.codebuddy/skills/`、`~/.workbuddy/skills/`，绝不污染插件 Git 仓库）。手动立即同步：`node ~/.gemini/config/plugins/projectxyy-combat/scripts/sync_sop.mjs --force`；长会话动笔前复核文风版本：`node ~/.gemini/config/plugins/projectxyy-combat/scripts/sync_sop.mjs --check-kb`。迭代规则/SOP 后直接在该插件目录 `git commit && git push` 即可全端分发。

---

## 五、汇报呈现规范（全彩 HTML 优先 · 强制兼容 Chrome 独立使用）

- 凡涉及**多模块排查结果、对比表格、排障分析、竞品调研或交付验收清单**，不要在聊天正文堆砌宽 Markdown 表格；统一创建**全彩、自包含、响应式且兼容 Chrome 独立直开**的 **独立 HTML Artifact 汇报**（`UserFacing: true`），在 Antigravity 右侧预览窗口呈现，**不要使用 `<agent-embed>` 在左侧聊天栏内联展开**。
- **Chrome 独立打开与全彩视觉硬性要求（严禁黑白素颜）**：
  1. **零外链依赖、Chrome `file://` 双击即用**：所有布局、网格、表格、卡片与交互样式必须 **100% 内联在 `<style>` 与原生 `<script>` 中**，禁止依赖外部受限 CDN（如宿主内部 `gstatic` Tailwind）才能正常排版，确保在 Chrome 浏览器离线直开或发给同事查看时绝不掉样式、不出现横向溢出。
  2. **自带完整彩色设计系统（严禁只用无 fallback 的宿主 CSS 变量）**：必须在 `:root`（默认清爽彩色浅色主题）与 `[data-theme="dark"]`（深色炫彩主题，右上角提供一键切换按钮）中显式定义**完整的十六进制/RGB 彩色调色板**——包含品牌主色（靛蓝/青蓝）、模块区分色（紫/蓝/绿/橙）、语义状态色（P0/错误珊瑚红、高风险/预警琥珀橙、正常/通过翡翠绿）及 `<canvas>`/SVG 图表实色，**严禁生成黑白灰单色页面**。
- **例外**：当用户明确索要**可直接复制发给同事的技能/ID 清单**（如 Markdown 表格清单）时，输出精简的独立 **Markdown Artifact**（`UserFacing: true`），聊天正文仅给要点摘要与文件链接。
- 聊天正文仅用简洁要点说明核心结论、附上汇报/清单文件链接并列出需要策划确认的事项。
