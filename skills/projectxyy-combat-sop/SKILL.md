---
name: projectxyy-combat-sop
description: >-
  《逍遥游》ProjectXYY 策划侧战斗内容制作与交付 SOP。当任务涉及技能新建或拆分（GA/流图/Timeline/TimeAction/SkillData）、
  功法技能表与伤害表、NodeCanvas 行为树（C0 JSON 通道或 MCP）、GE/Buff/GameplayTag、Excel 改表（大表+小表 zip/XML 手术）、
  Unity MCP（tz-unity）排障与 Perforce 交付检查时使用本技能。
---

# 《逍遥游》ProjectXYY 战斗内容制作与交付 SOP

> 完整原始文档备份见 [combat_agent_handoff.md](./references/combat_agent_handoff.md)。以下为实操流程与关键避坑索引。

---

## 1. Unity MCP（`tz-unity`）在 Mac + Antigravity 的使用

1. **为什么 Unity Mac 面板直接点「启动」会失败**：
   - 包内默认启动模式是仅限 Windows 的 `EXE win-x64`（在 Mac 直接被 `McpIntegrationWindow.cs` 拦截）；
   - 切到 `DLL net8` 后，GUI 版 Unity 的 PATH 常找不到 `~/.local/bin/dotnet`，且 `HasNet8Runtime()` 严格校验 `.NET 8`，而本机通常只有 `.NET 10`。
2. **已纳入 `XYY_Mac_Helper`（现 `v2.14.1` `⌘5` Mac 适配 6 模块 → Unity MCP 集成，`Resources/patches/unity_mcp_macos.json`）的正式修复**：
   - macOS 下默认且强制走 DLL 模式，自动探测 `~/.local/bin/dotnet`、`/usr/local/share/dotnet/dotnet`、`/opt/homebrew/bin/dotnet`、`~/.dotnet/dotnet` 等绝对路径；
   - `HasNet8Runtime` 放宽为 `version.Major >= 8` 并在启动 `McpServer.dll` 时注入 `DOTNET_ROLL_FORWARD=Major`；
   - 新增 `Antigravity` 部署目标（写入 `~/.gemini/config/mcp_config.json`）。
3. **桥接服务端与 Unity 客户端断连排障（重要）**：
   - 兜底脚本 `~/.gemini/config/plugins/projectxyy-combat/scripts/start_unity_mcp.sh` **仅拉起 `47123/47124` 的 `McpServer.dll`**，不代表 Unity 编辑器客户端已连接；若 `editor_state` 返回 `Unity Editor is not connected`，须直接请用户在 Unity 打开 `Window -> UnityMCP -> 集成窗口` 点击连接/启动，不要空轮询。
   - 若 Antigravity 宿主因会话早期断连缓存了 `tz-unity` 的 `connection refused`，连接恢复后 `call_mcp_tool` 仍报错时，可直接向 `http://127.0.0.1:47124/mcp` 发送 JSON-RPC 2.0 POST（请求头带 `Content-Type: application/json` 与 `Accept: application/json, text/event-stream`）调用工具。
4. **修改资产或 `.cs` 后必须自主走 MCP 触发编译与读控制台**：
   - 调用 `refresh_unity`（`compile: "request", wait_for_ready: true`）；触发脚本重编时它可能先返回 `resulting_state: "compiling"`（异步不阻塞），随后须用 `editor_state` 确认 `is_compiling == false && is_updating == false && ready_for_tools == true`。
   - 编译就绪后调用 `read_console`（`types: ["error"]` 等）核对编译/导入报错，并可抽查 `gas_ga_query` 验证新资产加载。
   - **Mac Console 已知噪音**：本机未装 Houdini 时 Console 常驻 1 条 `Could not find Houdini Engine library at /Applications/Houdini/Houdini20.5.487`（`HEU_Platform.cs`），属已知环境噪音，验收时重点确认 **0 条本次新增编译/资产导入报错**。
5. **Unity 资产优先走 `tz-unity` MCP / 原生管线；Timeline 暂无写工具时允许受控改 `.playable` + 走项目官方导出**（`Assets/Packages/Frameworks/GameplayAbilities/Editor/Mcp/`、`Assets/Editor/skill_editor/mcp/`）：
   - **安全红线**：严禁对 Unity YAML 做无边界粗暴正则批量替换（历史案例：2026-12-04 曾因正则改 `skill_group_name:` 多插换行导致 6 个 `bullet_data_711xx.asset` 触发 `Unable to parse file` 解析崩盘），且**严禁手改运行时导出的 `time_action/*.asset`**。在 `tz-unity` 尚无 Timeline 写工具时，允许对 `.playable` 做精准、上下文锚定的字段修改，但改完必须立即 `refresh_unity` + `read_console` 验零解析报错，再通过项目官方 TimeAction 导出管线重新生成 `.asset`。
   - **GAS 写/查工具**：`gas_tag_batch_create`（批量建冷却 Tag 首选：`action: "create"`、**`Names` 必须传 JSON 字符串数组**，严禁传 JSON 字符串、`FailureMode: "stop_on_error"`、`GenerateCode: true`、`RefreshAssetDatabase: true`）、`gas_ga_create`、`gas_ge_create`、`gas_mmc_create`、`gas_spell_editor_sync`（同步生成 `skill_data_<tid>.asset`、注册分组并投影 `ResSpellNew`）、`gas_ga_query`（`action: "get"` 时标识符参数大写开头 `Path`/`Guid`/`UniqueName`/`Name`）、`gas_ge_query`、`gas_tag_query`、`gas_asset_query`。
   - **Timeline / 阵型 / 行为树 / ECA 工具**：`timeline_query`、`phalanx_context` / `phalanx_explain` / `phalanx_schema` / `phalanx_recommend`、`bt_*`（完整编辑会话流）、`eca_builder`、`paradoxnotion_graph_query`。**修改 Timeline 必须同时包含 `.playable` 与官方导出的 `.asset` 两侧同步更新并纳入同一 CL**（严禁只改单侧，严禁手改导出的 `.asset`）。

---

## 2. 技能新建与批量 `1–3 级` 拆分（全链成套 + 共享排查）

### 2.1 一套独立技能涉及的资产（以 `tid` 为例）
1. **策划大表**：`client/dev/design/original_excel/法宝战斗/Global_法宝战斗_技能.xlsx`（`技能主表` / `伤害` 等 sheet）
2. **策划小表**：
   - `client/dev/design/excel/法宝战斗/法宝战斗_技能/Global_技能主表_ResSpellNew.xlsx`
   - 若拆分伤害：`client/dev/design/excel/法宝战斗/法宝战斗_技能/Global_伤害_ResSpellDmg.xlsx`（macOS APFS 大小写不敏感，导出日志可能显示小写 `global_...`，仍以 depot 原文件名为准）
   - 若属功法技能：`global_功法技能_ResGongfaSkill.xlsx` + `global_功法层级_ResGongfaLayer.xlsx`（及成长养成大表 `global_功法.xlsx`；仅在策划明确要求配置 `1~6层` 解锁映射时再改）
3. **冷却 Tag + 冷却 GE**：
   - Tag：`State.Spell.Cooldown.GA_S<tid>`（用 `gas_tag_batch_create` 同步写入三件套）
   - GE：`Assets/datas/gameplay_ability/GameplayEffectLib/CoolDown/GE_CDGA_S<tid>.asset`（注意 YAML 字段差异：`GameplayTagsAsset.asset` 存 `_stable_id` + 叶子 `_name` 如 `GA_S71017`；`GE_CDGA_S<tid>.asset` 的 `GrantedTags` 存 **`_hash_code`** + 全路径 `_name` `State.Spell.Cooldown.GA_S<tid>`）
4. **GA 资产**：`Assets/datas/gameplay_ability/GameplayAbilityLib/Spell/GA_S<tid>.asset`（`UniqueName: GA_S<tid>`、`SpellTid: <tid>`、`Cooldown` 指向独立 `GE_CDGA_S<tid>` GUID）
5. **流图**：`Assets/design/battle_assets/spell_flow/attack/skill_<tid>_flow.asset`（不要与其它需要独立演进的技能共用 `template_flow_*`）
6. **技能 Timeline 源 + 运行时产物（必须成对）**：
   - `.playable`：`Assets/design/public_editor/time_action_line/skill_timeline/skill_<tid>_tl.playable`
   - `.asset`：`Assets/design/public_assets/time_action/skill_<tid>_tl.asset`（`_name == skill_<tid>_tl`）
7. **子弹 Timeline 与子弹编辑器数据（含子弹技能必建）**：
   - 成对克隆全部段数 `bullet_<tid>_tl[_1.._N].playable` + `.asset`，同步替换技能 Timeline 中的子弹名称引用与子弹内的 `HurtId`（严禁残留 `bullet_70xxx` 或源技能 `HurtId`）
   - `Assets/design/public_editor/skill_editor_data/bullet/bullet_data_<tid>.asset`
8. **技能编辑器数据与分组注册（必须一并纳入 CL）**：
   - `Assets/design/public_editor/skill_editor_data/skill_data_<tid>.asset`
   - 分组索引注册：`Assets/design/public_editor/skill_editor_data/skill_group_gongfajiaofuban.asset` 与 **`Assets/design/public_editor/skill_editor_data/bullet_group_gongfajiaofuban.asset`（注意：`bullet_group_*` 直接位于 `skill_editor_data/` 根目录，不在 `bullet/` 子目录下）**
9. 以上所有 Unity 资产各自对应的 `.meta`（克隆 `.meta` 必须生成全局唯一全新 `guid`，严禁与源资产共用）。

### 2.2 功法技能批量拆 `1–3 级` 与自检避坑
- **ID 与隔离口径**：原技能保留原 ID 作为 `1级`（但须从共用 `70xxx` GA/流图/Timeline 彻底独立），`2级`/`3级` 分配经全表查重确认空闲的新 ID；**不动原共享 `70xxx` 资产及 NPC 镜像行（如 `72xxx`/`73xxx`）**。
- **受控改 `.playable` + 官方导出**：GAS / `skill_data` / `bullet_data` 优先走 `tz-unity` MCP，禁止用无边界正则批量手改 YAML；Timeline 在暂无写工具时可精准修改 `.playable` 后走 Unity 官方 TimeAction 导出管线生成 `.asset`，严禁直接手改导出的 `.asset`。
- **拆完必须让 Unity 重新导入**：调用 `refresh_unity` 完成导入与编译，否则运行期 `TimeActionGroup.TryLoad` / 资源索引会静默失败。
- **成对自检（注意参数与历史噪音）**：
  ```bash
  python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/check_timeaction_pairs.py
  ```
  - 该脚本**不接受 `--unity` 标志**（直接无参跑默认 Mac 路径，或用第 1 个位置参数传 Unity 根路径）；
  - 全库存在历史遗留异常（老孤儿与表演 `.playable`），验收时须按本次涉及的技能 ID 过滤确认 **0 异常**。
- **技能命名三端一致（表 — 技能编辑器 — 行为树黑板，强制）**：同一 `SpellTid` 的技能名称必须在 **Excel 技能主表（`ResSpellNew` `#` 列）**、**技能编辑器（`skill_data_<tid>.asset` 的 `skillName`）**、**行为树共享/本地黑板变量名（`技能GA#<技能名>`）** 三处严格一致，以策划表 `#` 列（及 `gas_spell_editor_sync` 同步后的 `skillName`）为单一真相源。严禁在黑板里沿用旧名（如拿 `技能GA#血枪` 指代 `雷狱`）、私加自定义前缀（如 `法宝_` / `二阶段填充_`）或重复建指向同一 GA 的变量；黑板变量改名时必须同步更新 `m_Keys`、`RefIds._name` 与所有引用该 `_targetVariableID` 的行为树节点 `_name` 字段。
- **过滤 Unity 顺带重序列化的无关 `.playable`**：Unity 刷新时可能顺带改写其他历史 `.playable` 的新增默认字段（如 `UseViewRootForSnap`、`MoveIgnoreClipDuration`），交付前用 `p4 status` 按本次任务 ID 核对，避免把无关历史 `.playable` 混进 CL。

---

## 3. 行为树（NodeCanvas）

1. **双通道选择**：
   - **优先 `tz-unity` `bt_*` MCP**（当 `tz-unity` 在线且为常规查看/局部补丁时）：用 `bt_summary` / `bt_tree` / `bt_nodes` / `bt_blackboard` 只读探查，编辑走 `bt_begin_edit` → `bt_validate_patch` → `bt_patch` → `bt_audit_after_patch` → `bt_commit_edit`（异常走 `bt_rollback_edit`）。
   - **C0 JSON 文件通道**（大批量结构重构或 MCP 离线时）：
     - 先用 `bt_outline.py <asset>` 看结构；无 JSON 时用 C0 `export` 模式导出。
     - 把 JSON 拷贝到 `Assets/` **之外**修改（`Assets/.../json/*.json` 会被导出覆盖）。
     - 修改后校验：`python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/bt_json_tool.py verify <json>`。
     - **必须先备份** `.asset`、`.asset.meta`、`.json`，再写 `<UnityProject>/Temp/bt_import_once.txt`（第 1 行资产路径、第 2 行 JSON 路径、第 3 行 `import`/`export`/`clone`/`delete`）。
     - 看 `<UnityProject>/Temp/bt_import_result.txt`；看到 `WARN 节点数没变` 立即查 `Editor.log` 搜 `Exception`。
2. **必避坑**：
   - 节点外层 `$type` 和内层 `_action`/`_condition` `$type` 缺一不可；
   - `_sourceNodeID: 0` 会被 Newtonsoft 省略，解析要兼容；
   - `canvasGroups.rect` 在 JSON 里是 `{xMin,yMin,xMax,yMax}`，不是 YAML 的 `{x,y,width,height}`；
   - `localBlackboard` 会整体覆盖资产本地黑板，不可传空 `{}` 覆盖；
   - 必须保留 `ShardBlackboardName`；
   - 若工作区缺少 `Assets/Editor/BtJsonImportWatch.cs`，源码见 [combat_agent_handoff.md §8.1](./references/combat_agent_handoff.md)。
3. **行为树排版与模块注释框硬门禁（强制：只要是产出的行为树，排版 + comments 两者缺一不可，少做任一项均视为未完成交付）**：
   - **为什么不能用固定偏移**：NodeCanvas 中节点宽高（`node.rect.size`）仅在 `OnGUI` 绘制时临时计算、不序列化进 `.asset`（`Editor.Node.cs`），且默认图标模式下节点框内**不渲染 `_name` 标题**，只渲染图标 + 任务 `info` 摘要（实测尺寸：Composite `~100×48`、Decorator `~100×68`、标准 Action `~120–220×64–96`、宽 Condition/SubTree `~260–280×68–80` + 底部 `_comment` 注释框高度）。`bt_patch` 默认增量插入常把多个节点堆叠在同一坐标，交付前必须重排。
   - **标准排版算法与约束**：按各节点真实图标模式尺寸（或 `--uniform-max` 统一最大节点尺寸标准）配合**同层 Y 齐平 + Reingold-Tilford 多层轮廓紧凑算法**重排（默认 `H_GAP = 40px`、`V_GAP = 60px`、`20px` 网格吸附，根节点归中 `(0, 0)`、`_translation = {600, 100}`）；**必须严格保持每个父节点下子节点从左到右的 X 顺序与原 `_connections` 执行顺序完全一致（`x_inv == 0`）**，并经全局两两 AABB 碰撞断言零重叠（`overlaps == 0`）。
   - **直接复用现成脚本（禁止裸手算坐标）**：
     ```bash
     python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/bt_layout.py --dry-run <bt.asset 或目录>
     python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/bt_layout.py --fix-clone-name <bt.asset 或目录>
     ```
   - **清理 `m_Name` 叠加 `(Clone)` 残留**：`tz-unity` `bt_patch` / `bt_rollback_edit` 内部用 `Object.Instantiate` 做回滚快照并在失败回滚时 `EditorUtility.CopySerialized` 覆写原资产，会往 `.asset` 第 13 行 `m_Name` 叠加 `(Clone)` 后缀；交付前用上述 `--fix-clone-name` 一并恢复为文件名，随后 `refresh_unity` + `read_console` 验零报错。
   - **逻辑模块注释框（`_canvasGroups`）写法与强制规范（所有行为树必配）**：
     - **划分粒度**：严格按**真实战斗/行为逻辑模块**划框（例如「入场布阵+挂盾」「转场吸星连击」「第1/2/3轮法宝+远程对峙」「QTE破盾窗口」「碎盾受击等待」「清旧盾转段」「近身击退」「阶段招式循环」等）；**严禁整棵树只套 1 个大框，也严禁每 2～3 个孤立节点乱拆微框**。
     - **自动大小与边距公式**：必须开启 **`autoGroup: 1`**（NodeCanvas `Autosize`），初始 `rect` 按 NodeCanvas 源码 `CanvasGroup(NC).cs:50` 官方公式 `ExpandBy(30, 65, 30, 30)` 计算（左减 `30`、顶减 `65` 含 25px 标题栏、右加 `30`、底加 `30`，宽度至少覆盖 `标题文字宽 + 110px` 防止遮挡右上角 `Autosize` 勾选框）。
     - **防碰撞间距与 4 项断言**：排版时不同模块间水平留白 `MODULE_GAP >= 100px`（`30 + 40 + 30`）、有框体起始的层级上方垂直留白 `V_GAP_GROUP_TOP >= 100px`（`> 65px` 框顶）；写入前必须断言：**① 节点两两零重叠；② 子节点 X 序零反转；③ 每个框完整包裹本模块全部节点且不触碰任何外部节点（防 `autoGroup: 1` 误吸邻近节点）；④ 框体两两严格不相交**。
     - **标准 YAML 写法**（位于 `_graphSource` 内 `_connections:` 与 `_localBlackboard:` 之间，中文用 `\uXXXX` 转义）：
       ```yaml
           _canvasGroups:
           - name: "\u5165\u573A\u5E03\u9635+\u63021\u5C42\u76FE"
             rect:
               serializedVersion: 2
               x: -1200
               y: 75
               width: 860
               height: 460
             color: {r: 0.2, g: 0.55, b: 0.95, a: 0.14}
             autoGroup: 1
       ```
     - **推荐语义配色（淡色半透明 `a: 0.14`，适配 Unity 深色皮肤）**：入场/布阵/穿盾/装槽 蓝 `{0.20, 0.55, 0.95, 0.14}`｜吸星/索敌/近身反打 橙 `{0.95, 0.60, 0.15, 0.14}`｜法宝轮次/核心循环/阶段调度 紫 `{0.65, 0.35, 0.95, 0.14}`｜QTE/癫狂/关键机制 红 `{0.95, 0.25, 0.25, 0.14}`｜受击等待/保护/清盾转段 青 `{0.20, 0.80, 0.55, 0.14}`。
4. **黑板技能名三端一致（强制）**：行为树共享/本地黑板上所有 `技能GA#` 变量名必须与 Excel `ResSpellNew` `#` 列及 `skill_data_<tid>.asset` 的 `skillName` 严格一致（格式 `技能GA#<技能名>`），不得残留重复指向同一 GA 的冗余变量。

---

## 4. GE / Buff / Tag / 门闩 / 投技

- **Buff 播动画**：必须用 `GameplayCueTimeActionDurational` + 成对的 `buff_<tid>.playable` / `.asset`；`GameplayCueTimeActionOneShot` 只管起播不管停。
- **动画与骨架**：配 `TimeAction_Anim` 前先确认目标模型目录下存在对应 `.anim` 且 Rig 匹配（`TimeAction_Anim` 播不出是静默的）；`_infinite: 1` 需确认 clip 的 `m_LoopTime: 1`。
- **禁操作正确配法**：`GrantedTags` 加 `Restriction.Input.DisableMove`（停移动）+ `BlockAbilityTags: [Asset.Spell]`（禁技能）+ 按需加 `State.Buff.Stunned`；只加 `Stunned` 禁不了操作。
- **投技（Grab）**：`TimeActionHandler_Grab` 会自己 `AddBuff` 并在结束时移除，**禁止**再用 Buff 轨重复加同一个 tid，否则投技整段不成立。
- **周围有某状态才能放**：走程序门闩 `ProximityTargetGateConfig` + `ProximityGatedSpellAbilityAsset`，不要自写每帧扫描。
- **Tag 三件套同步**：`ProjectSettings/GameplayTagsAsset.asset`、`TagLib.gen.cs`、`GameplayTagsManager.gen.cs`（改前先 `p4 opened` 确认无人占用）。

---

## 5. Excel 改表、Mac 导表与并发过期重放

### 5.1 改表基本规范
- **改前必先拉新（强制）**：修改任何 Excel 大/小表前，先跑 `p4 -C utf8 fstat` 核对 `haveRev == headRev`；只要落后于 `#head`，必须先 `p4 sync` 再 `p4 edit`，禁止在过期版本上改表。
- **大表 + 小表整组 checkout 到同一 CL**；批量改表脚本务必写成**可重复执行的幂等脚本**并保留在会话 `scratch/` 目录，便于遇并发提交时 10 秒安全重放。
- **禁用 `openpyxl` 保存，且严禁 `ElementTree.tostring` 整文件重序列化原生 Excel XML**：
  - `openpyxl` 保存会损坏 `externalLinks`、`calcChain`、`printerSettings`；
  - Python `xml.etree.ElementTree.tostring()` 整文件重写 `sheet*.xml` 时，会静默丢弃树中未直接引用的命名空间声明（如 `xmlns:x14ac`、`xmlns:xr2`、`xmlns:xr3`），却保留 `mc:Ignorable="x14ac xr2 xr3"`，导致 Excel 直接判定文件损坏（2026-12-11 CL `246110` 实战踩坑）。
  - 正确做法：在完好原生 `.xlsx` 基底上做**纯字符串级幂等 zip/XML 手术**（参考 `scripts/add_buff_rows_v3.py`），原封不动保留原始 XML 声明、`xmlns:*` 声明与既有行字节，仅做 `<dimension>` / 行追加 / `sharedStrings` 更新。
- **克隆行公式降级**：带 `<f>` 的单元格（尤其是共享公式 `<f t="shared" ... si="0">`）必须降级为静态值写回，禁止出现重复 `si`。
- **`sharedStrings` `count` 重算**：必须等于全工作簿所有 `xl/worksheets/sheetN.xml` 中 `<c ... t="s">` 引用总数，不可只加新增条数。
- **先关 Excel 再操作文件**（检查 `~$*.xlsx` 锁文件），改完后必须跑下述 **5.4 改表 / 导表 OOXML 硬自检**。

### 5.2 Mac 原生导表与 `XYY_Mac_Helper` v2.14.1 工具链
- **人工入口**：`XYY_Mac_Helper` v2.14.1 单窗工作台（`⌘1` 总览/Watchdog v5、`⌘2` 导表工具、`⌘3` 提交工具 SubmitTool + 关联 TAPD、`⌘4` TAPD 看板与置顶浮窗、`⌘5` Mac 适配 6 模块分组）。
- **Agent 导表入口（CLI / `xyy-export` MCP）**：
  - CLI 正确语法（**`--workspace` 必须位于子命令之前**，**`--tables-json` 必须传内联 JSON 字典字符串**，非文件路径）：
    ```bash
    ~/.local/bin/xyy-export --workspace /Volumes/UnityMac/WorkSpace_Ryan_Mac \
      run-pipeline --tables-json '{"/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/dev/design/original_excel/法宝战斗/Global_法宝战斗_技能.xlsx": ["技能主表", "伤害"]}' \
      --checkout-cl <CL> --json
    ```
  - MCP 工具：`exporter_scan_tables` / `exporter_check_sync` / `exporter_export_sheets` / `exporter_run_bintools` / `exporter_verify_cl`。
  - **验收标准**：`formulas_written == 0`、`bintools.check_errors == []`、本地 `data.bytes` 已更新且**绝不把 `data.bytes` 收进提交 CL**。
- **Agent 与 `~/.local/bin/xyy-submit` 的边界**：可用 `info` / `list-cls` / `cl-detail` / `reconcile-preview` 等辅助查询与校验，**严禁调用 `xyy-submit submit`**（提交权归自然人）。

### 5.3 二进制 Excel 过期 / 并发提交「安全重放」流程
当 `.xlsx`（`binary+F`）已在 pending CL 中但提交前被同事抢先提交导致过期或 P4V 标黄（`unresolved`）时，**严禁执行 `p4 resolve -ay`**（会覆盖他人提交）：
1. 跑 `p4 -C utf8 resolve -n` 与 `p4 -C utf8 filelog -l -m 2 <depotFile>`，看清过期文件与他人提交说明。
2. 先将本地已改好的大/小表完整备份到会话 `scratch/` 目录。
3. 对待 resolve 的二进制 `.xlsx` 写 UTF-8 路径清单并执行 **`p4 -C utf8 -x args.txt resolve -at`**（以 `#head` 覆盖为新基线，同时保持文件仍在原 pending CL 的 `edit` 状态；若尚未 sync，则备份后 `p4 revert` → `p4 sync` → `p4 edit -c <CL>`）。
4. 对比新 `#head` 与旧基线，确认他人新增行与本次新增 ID **零冲突**。
5. 重新运行幂等改表脚本 → 重新运行 `xyy-export run-pipeline` 生成小表并跑 `BinTools`。
6. 复核：导出小表同时包含他人新增行与本次全部行、`formulas_written == 0`、`p4 resolve -n` 为空、CL 中 0 `.bytes`。

### 5.4 改表 / 导表 OOXML 硬自检（强制，交付前必跑）
凡修改或导出任何 `.xlsx`（大表或小表），在 `BinTools` 跑通前后**必须**执行统一 OOXML 自检脚本，**返回码必须为 `0`（0 ERROR）**：
```bash
python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/check_excel_ooxml.py --cl <CL> --workspace /Volumes/UnityMac/WorkSpace_Ryan_Mac
# 或直接指定单个/多个文件（--strict 会连同 ET 声明/openpyxl 警告一并拦截）
python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/check_excel_ooxml.py --strict <大表.xlsx> <小表.xlsx>
```
脚本强制校验 9 项红线（缺一不可）：
1. **ZIP & XML 完整**：`testzip() is None` 且所有 `.xml`/`.rels` 可正常解析；
2. **`[Content_Types].xml` 正确**：拦截 `/xl/sharedStrings.xml` 漏写 `spreadsheetml.` 等致命 ContentType 拼写错（会导致 `openpyxl` `IndexError` 与 Excel 异常）；
3. **`mc:Ignorable` 命名空间闭包**：`mc:Ignorable` 列出的每个前缀（`x14ac`/`xr2`/`xr3` 等）必须在同文件声明对应 `xmlns:<prefix>=`；
4. **无 `ElementTree` 命名空间/声明污染**：零 `xmlns:ns0=` 自动前缀，告警 `<?xml version='1.0'` 非标准单引号声明；
5. **`sharedStrings` 一致性**：`uniqueCount == 实际 <si> 数`、`count == 全工作簿所有 sheet <c t="s"> 引用总数`、零索引越界；
6. **行列序严格递增**：行号递增、单元格行号与所在 `<row r>` 匹配、同行内列号递增；
7. **共享公式无冲突**：同 sheet 不出现重复 `t="shared" ref=... si="N"`；
8. **小表零公式**：`excel/` 路径下导出的小表必须 `0` 条 `<f>` 公式；
9. **`openpyxl` 可读性**：`openpyxl.load_workbook(..., data_only=False)` 零异常加载（`--strict` 同时要求零 `UserWarning`）。

---

## 6. 交付前检查清单与只读审计

1. **只读代码链路审计**（逻辑/技能链路改动必做）：拉只读 subagent 核查从表/入口 → GA → 流图 → Timeline/TimeAction → 数值/Buff 的源码，输出「文件:行号」证据。
2. **交付自检**：
   - 所有 `edit` 状态文件经 `p4 fstat` 验证 `haveRev == headRev`，且 `p4 resolve -n` 为空；
   - **所有涉及改动/导出的 Excel 大表与小表**：已通过 `check_excel_ooxml.py --cl <CL>`（0 ERROR）与 `BinTools`（`check_errors == []`）双自检，大/小表数据一致、小表 0 公式、无 `data.bytes` 混入 CL；
   - `check_timeaction_pairs.py` 过滤确认本次涉及 ID 0 孤儿、0 未导出且 `_name == 文件名`；
   - **所有产出的行为树**交付前必须同时满足「排版 + comments 两者缺一不可」：① 防重叠紧凑排版（`H_GAP=40`、`V_GAP=60`、跨模块 `MODULE_GAP>=100`、框顶 `V_GAP>=100`、`20px` 网格、`overlaps == 0`、`x_inv == 0`、`m_Name` 无 `(Clone)`）；② 逻辑模块 `_canvasGroups` 注释框（`autoGroup: 1`、`ExpandBy(30,65,30,30)`、框体互不重叠且不误框外部节点）；③ 技能名在 Excel `ResSpellNew`、`skill_data_<tid>.asset`、行为树黑板 `技能GA#<技能名>` 三端 100% 一致；
   - 新增/改动文件（含 `skill_data`/`bullet_data`/分组索引与全部 `.meta`）全部在自己的新 pending CL 内，无 `.bytes` 混入，相关目录 `p4 status` 无遗漏、无无关重序列化 `.playable` 混入（含 `@`/`#`/`%`/`*` 的 P4 路径注意转义为 `%40` 等）；
   - `tz-unity` 在线时已执行 `refresh_unity` → `editor_state` 就绪 → `read_console` 确认 0 新增报错；
   - 未留临时 `.cs` 修改，未执行 `p4 submit` 或 `xyy-submit submit`；
   - 写清改动文件列表、实质 diff、验证证据、并发风险与待确认项。

---

## 7. 人文台词、起名工作与《凡尘劫·叙事知识库》联动（强制）

凡战斗策划工作涉及**新建/修改技能名、招式名、功法名、Buff 名、法宝/丹药/器物名、怪物/NPC 名、技能/物品描述短注**，或涉及**战斗台词、战斗叙事合集、BOSS 阶段语音、画外音、对白与 OS**：

1. **必须先加载同插件叙事技能**：[`chi-wentao-narrative-style`](../chi-wentao-narrative-style/SKILL.md)，并按需读取其 `references/cultivation-design.md`、`references/core-style.md`、`references/forms.md`。
2. **必须先检索【凡尘劫·叙事知识库】（只读访客 API，免鉴权）**：
   - `base`：`http://192.168.20.246:8080`
   - `GET {base}/api/tree`（目录树）｜`GET {base}/api/search?q={关键词}`（全文搜索）｜`GET {base}/api/file?path={相对路径}`（读文档）｜`GET {base}/api/download?path={相对路径}`（下载原文）
   - 严禁调用上传/编辑/删除接口；若网络不可达须向策划声明尚未完成知识库设定校验。
3. **核心红线**：从修真世界机理与既有宗门/地域谱系出发起名和写台词，严禁武侠/普通古代逻辑套修真词，严禁 AI 空洞玄幻大词（如“宿命/永恒/深邃/苍穹”）、热血宣言与翻案腔。
