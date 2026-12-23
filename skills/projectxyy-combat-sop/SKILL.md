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
   - **GAS 写/查与运行态工具**：`gas_tag_batch_create`（批量建冷却 Tag 首选：`action: "create"`、**`Names` 必须传 JSON 字符串数组**，严禁传 JSON 字符串、`FailureMode: "stop_on_error"`、`GenerateCode: true`、`RefreshAssetDatabase: true`）、`gas_ga_create`、`gas_ge_create`、`gas_mmc_create`、`gas_spell_editor_sync`（同步生成 `skill_data_<tid>.asset`、注册分组并投影 `ResSpellNew`）、`gas_ga_query`（`action: "get"` 时标识符参数大写开头 `Path`/`Guid`/`UniqueName`/`Name`）、`gas_ge_query`、`gas_tag_query`、`gas_asset_query`、**`unit_runtime_state`**（Play Mode 运行态只读排查玩家或任意单位的 Buff / GE / Tag / 能力 / 姿态）。
   - **Timeline / 阵型 / 行为树 / ECA 工具**：`timeline_query`、`phalanx_context` / `phalanx_explain` / `phalanx_schema` / `phalanx_recommend`、`bt_*`（完整编辑会话流）、`eca_builder`、`paradoxnotion_graph_query`。**修改 Timeline 必须同时包含 `.playable` 与官方导出的 `.asset` 两侧同步更新并纳入同一 CL**（严禁只改单侧，严禁手改导出的 `.asset`）。

   #### TimeAction 官方导出安全模板（严禁在 Domain Reload 同步调用）
   - **硬红线（2026-12-23 实证 + 引擎程序确认）**：**严禁在 `[DidReloadScripts]` 或 `[InitializeOnLoad]` 静态构造体同步路径内调用 `EdSpellTimelineExportUtil.ExportTimelines`、`MonsterDataExporter.Export`、`AssetDatabase.SaveAssets/Refresh`**（会诱发嵌套域重载，叠加 Unity `2022.3.62f2c1` 退 Play Mode 残留 `AsyncInstantiateOperation` 直接 `SIGSEGV 0x10` 崩溃）；**退 Play Mode 后勿紧接着修改/投放 `.cs` 触发域重载**。
   - **标准安全流程**：先写 `Temp/xyy_export_once.txt`（每行一条 `Assets/.../*.playable` 路径）→ 在 `Assets/Editor/` 放一次性触发脚本（如下模板，适用于 `ExportTimelines` / `MonsterDataExporter.Export` 等无 MCP 写入口的官方导出器）→ `refresh_unity(compile="request")` → 读取 `Temp/xyy_export_result.txt` 确认 `OK` → **立刻删除临时 `.cs`、`.cs.meta`、`Temp/xyy_export_*.txt`** → 再跑 `refresh_unity` + `read_console` 验零报错、零残留与 `check_timeaction_pairs.py`。
   ```csharp
   // 禁止上传·仅用于本地验证
   using System;
   using System.Collections.Generic;
   using System.IO;
   using summer.editor;
   using UnityEditor;
   using UnityEngine.Timeline;

   [InitializeOnLoad]
   internal static class __TempSafeTimelineExporter
   {
       private const string TriggerPath      = "Temp/xyy_export_once.txt";
       private const string ResultPath       = "Temp/xyy_export_result.txt";
       private const string SessionKeyPrefix = "XYY.TempSafeTimelineExporter";

       static __TempSafeTimelineExporter() => EditorApplication.delayCall += RunOnce;

       private static void RunOnce()
       {
           if (!File.Exists(TriggerPath)) return;
           var runKey = $"{SessionKeyPrefix}.{File.GetLastWriteTimeUtc(TriggerPath).Ticks}";
           if (SessionState.GetBool(runKey, false)) return;
           if (EditorApplication.isCompiling || EditorApplication.isUpdating)
           {
               EditorApplication.delayCall += RunOnce;
               return;
           }
           if (EditorApplication.isPlayingOrWillChangePlaymode)
           {
               File.WriteAllText(ResultPath, "SKIP: PlayMode active, exit PlayMode first.\n");
               return;
           }
           SessionState.SetBool(runKey, true);
           var paths = File.ReadAllLines(TriggerPath);
           File.Delete(TriggerPath);
           try
           {
               var list = new List<TimelineAsset>();
               var missing = new List<string>();
               foreach (var raw in paths)
               {
                   var p = raw.Trim();
                   if (string.IsNullOrEmpty(p) || p.StartsWith("#")) continue;
                   var tl = AssetDatabase.LoadAssetAtPath<TimelineAsset>(p);
                   if (tl != null) list.Add(tl); else missing.Add(p);
               }
               if (list.Count > 0) EdSpellTimelineExportUtil.ExportTimelines(list, false);
               File.WriteAllText(ResultPath, missing.Count == 0 && list.Count > 0
                   ? $"OK: exported {list.Count} timelines\n"
                   : $"ERR: exported={list.Count}, missing=[{string.Join(", ", missing)}]\n");
           }
           catch (Exception ex) { File.WriteAllText(ResultPath, $"ERR: {ex}\n"); }
       }
   }
   ```
6. **Play Mode 运行态单位状态速查路径（`unit_runtime_state`，复用 Buff 调试工具与 GAS 调试器接口）**：
   - **工具位置与底层数据源**：`Assets/Editor/MCPTools/UnitRuntimeStateTool.cs`（`tz-unity` MCP `gas` 组），只读直连项目既有调试接口：
     - **Buff 调试窗口核心接口**（`程序/战斗/Buff调试` → `BuffRuntimeDebuggerWindow`）：`GameInstance.Instance.GetSystem<I_BuffService>()?.Diagnostics.FillSnapshots(...)`；
     - **GAS 运行态接口**（同 `GASDebugModule`）：`TZAbilitySystemComponent` 的 `GameplayEffectContainer.BorrowGameplayEffects()`、`GameplayTagCountContainer`、`BlockedAbilityTags`、`AbilityContainer.AllGameplayAbilitySpecs`；
     - **3C 移动姿态**：`CharacterBlackboardComponent.Blackboard.BigworldStanceInfo`。
   - **标准调用流程（Play Mode 下直接调 `tz-unity` `unit_runtime_state`）**：
     1. **查当前主角全量状态**（Buff + GE + Tag + 阻断能力 Tag + 激活 GA + 姿态）：
        ```json
        { "action": "inspect" }
        ```
        常用可选过滤参数：`include_terminal: true`（含已结束/添加失败的 Buff 诊断记录）、`buff_tid: 1000022`（精确查某 Buff）、`tag_filter: "Fly"`（按关键词过滤 Tag）、`include_all_tags: true`（含父级继承 Tag）、`include_all_abilities: true`（含全部已授予 GA）。
     2. **查任意 NPC / 怪物状态**：先调 `{ "action": "list_units" }` 获取主角与当前 Buff 诊断中的全部 `rid`（含 `tid` 与活跃 Buff 数），再调 `{ "action": "inspect", "rid": "<目标rid>" }`。
   - **实战原则**：遇到“某效果/限制不生效”或“闪避/移动/飞行被意外禁用”时，Play Mode 下**第一时间跑 `unit_runtime_state(action="inspect")`** 对账 `buffs` ↔ `active_effects` ↔ `explicit_tags` / `blocked_ability_tags`，先确认挂在身上的真实 Buff Tid 与 GE 名，避免盲改错资产（2026-12-16 踩坑：主线 `10100` 挂的是 `1000022 / GE_GE_BuffJinFei`，而非 `1000047 / GE_DisableRunFly`）。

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
- **克隆行公式处理（严格区分「普通数据表」与「技能伤害公式表」）**：
  - 导出的小表（`excel/` 目录）必须零公式（纯缓存值）；非公式类普通大表（如 `global_buff_战斗.xlsx`）若克隆行带有意外共享公式 `<f t="shared" ... si="0">`，可降级为静态值以避免重复 `si`；
  - **【绝对红线】`Global_法宝战斗_技能.xlsx` 的 `伤害` 页严禁降级 `<f>` 或直接手填静态计算值**！新增/克隆行必须写入完整的 22 列独立 `<f>` 公式与精确缓存 `<v>`，详见下文 **§5.6 技能伤害表填写与公式红线**。
- **`sharedStrings` `count` 重算**：必须等于全工作簿所有 `xl/worksheets/sheetN.xml` 中 `<c ... t="s">` 引用总数，不可只加新增条数。
- **先关 Excel 再操作文件**（检查 `~$*.xlsx` 锁文件），改完与导表后必须跑下述 **5.4 OOXML 硬自检** 与 **5.5 P4 基准单元格级语义 Diff 硬门禁**。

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
  - **验收标准**：`formulas_written == 0`、`bintools.check_errors == []`、`check_excel_ooxml.py` 与 `check_excel_p4_diff.py` 均 0 ERROR、本地 `data.bytes` 已更新且**绝不把 `data.bytes` 收进提交 CL**。
- **Agent 与 `~/.local/bin/xyy-submit` 的边界**：可用 `info` / `list-cls` / `cl-detail` / `reconcile-preview` 等辅助查询与校验，**严禁调用 `xyy-submit submit`**（提交权归自然人）。

### 5.3 二进制 Excel 过期 / 并发提交「安全重放」流程
当 `.xlsx`（`binary+F`）已在 pending CL 中但提交前被同事抢先提交导致过期或 P4V 标黄（`unresolved`）时，**严禁执行 `p4 resolve -ay`**（会覆盖他人提交）：
1. 跑 `p4 -C utf8 resolve -n` 与 `p4 -C utf8 filelog -l -m 2 <depotFile>`，看清过期文件与他人提交说明。
2. 先将本地已改好的大/小表完整备份到会话 `scratch/` 目录。
3. 对待 resolve 的二进制 `.xlsx` 写 UTF-8 路径清单并执行 **`p4 -C utf8 -x args.txt resolve -at`**（以 `#head` 覆盖为新基线，同时保持文件仍在原 pending CL 的 `edit` 状态；若尚未 sync，则备份后 `p4 revert` → `p4 sync` → `p4 edit -c <CL>`）。
4. 对比新 `#head` 与旧基线，确认他人新增行与本次新增 ID **零冲突**。
5. 重新运行幂等改表脚本 → 重新运行 `xyy-export run-pipeline` 生成小表并跑 `BinTools`。
6. 复核：跑 `check_excel_ooxml.py --cl <CL>` 与 `check_excel_p4_diff.py --cl <CL> --allow-ids <本次ID>` 确认同时包含他人新增行与本次全部行（0 删行、0 清空）、`formulas_written == 0`、`p4 resolve -n` 为空、CL 中 0 `.bytes`。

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

### 5.5 改表 / 导表后 P4 基准单元格级语义 Diff 硬门禁（强制，防误删与越界改动）
历史曾多次发生导表或修错过程中静默删除原表行/列、清空已有单元格、或“为了消除报错而改坏原有表内容”的事故。凡涉及任何 Excel 大表或小表修改/导出，在 `xyy-export` / `BinTools` 完成后、交付 CL 前，**必须**执行与 P4 基准版的单元格级语义 Diff 校验，**返回码必须为 `0`（0 ERROR）**：
```bash
python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/check_excel_p4_diff.py \
  --cl <CL> \
  --workspace /Volumes/UnityMac/WorkSpace_Ryan_Mac \
  --allow-ids <本次feature涉及的逗号分隔ID列表>
# 若仅检查单个/多个文件（不传 --allow-ids 也会打印全部新增与修改行，并拦截所有删行/清空/缩水）：
python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/check_excel_p4_diff.py --workspace /Volumes/UnityMac/WorkSpace_Ryan_Mac <大表.xlsx> <小表.xlsx>
```
脚本默认强制拦截 9 条红线（命中任一条即返回非 0 阻断交付）：
1. **过期版本拦截（`STALE_FILE`）**：`haveRev != headRev` 直接报错；
2. **删工作表拦截（`DELETED_SHEET`）**：P4 基准中任意工作表在本地丢失；
3. **表头/元信息清空拦截（`HEADER_META_WIPED`）**：第 1～4 行（`程序英文名`、表名、类型/备注行）已有非空元信息被清空；
4. **删列/改列名拦截（`DELETED_OR_CHANGED_COLUMN`）**：表头字段列被删或改名；
5. **删行拦截（`DELETED_ROWS`）**：P4 基准中任意主键行在本地消失；
6. **清空已有单元格拦截（`WIPED_CELLS`）**：已有行或辅助表中任意非空单元格变为 `None`/空串（精准捕获导表丢缓存值、截断尾部列或公式损坏）；
7. **内容净缩水拦截（`CONTENT_SHRINKAGE`）**：工作表非空单元格总数较 P4 基准净减少；
8. **越界修改拦截（`OUT_OF_SCOPE_ID`）**：传入 `--allow-ids` 时，凡不在当次 feature 白名单内的 ID 发生新增/修改/删除一律阻断；
9. **全大表公式静默静态化拦截（`FORMULA_DROPPED` / `SMALL_TABLE_HAS_FORMULAS`）**：扫描全部工作表原始 XML `<f>`，任何基准含公式的单元格在本地丢失 `<f>`（被静态化覆盖）立即阻断并按行汇总缺失列；导出的 `excel/` 小表若残留 `<f>` 同样直接阻断。

**执行纪律（铁律）**：
- **绝不允许为了“导表不报错”或“自检过绿”而删除无关行/列、清空异常字段或破坏原有表内容**；
- **严禁默认传 `--allow-wipe` / `--allow-shrink` / `--allow-delete` / `--allow-formula-drop` 绕过门禁**：仅当用户/本次 feature 明确要求删除指定 ID、清空特定字段或将外部引用行刻意脱离静态化时才允许精确放行（如 `--allow-delete <明确要删的ID>`），且必须在交付清单中逐条披露被删/被清空/被静态化的原公式与旧值供自然人复核；
- **大表 ↔ 小表增量对称核对**：肉眼核对脚本输出的每张大表与对应导出的小表 `rows / cells (Δ) / +add / -del / ~mod` 完全一致，且所有 `[+ADD]` / `[~MOD]` 条目 100% 仅服务于当次 feature。

### 5.6 技能伤害表（`Global_法宝战斗_技能.xlsx` · `伤害` 页）填写与公式红线（强制）

> **事故教训（2026-12-16 / 2026-12-18 多次实发）**：有 Agent 在 `伤害` 页新增技能伤害行时，直接把计算结果写死为静态值（丢弃 `B / D / G / Q / AZ～BO` 公式，甚至把 `BO` 静态写死为错误文字 `"夹下限"`），或拍脑袋填入 `AV 僵直 = 0 / 1 / 2`、`AQ CD = 0`、把炼气期技能错填成 `AP = 11`（筑基期），导致调参不联动、校验失效与局内伤害严重失真。以下规则为硬性红线，违反一律阻断交付。

#### 1. 绝对禁止直接填值的 22 个公式列（必须保留/写入完整独立 `<f>` 公式 + 精确缓存 `<v>`）
- **导出与展示列（6 列）**：
  - `B`（期望伤害）：`ROUND(INDEX(数值参数!$F$19:$F$48,IF(ISNUMBER(AP{r}),MIN(30,MAX(1,INT(AP{r}))),1))*G{r}/10000+Q{r},1)`
  - `D`（伤害倍率参考）：`G{r}/10000`
  - `G`（攻击力倍率）：`IF($AO{r}="",AH{r},BL{r})`
  - `Q`（伤害附加值）：`IF($AO{r}="",AI{r},BM{r})`
  - `AD`（护身固定伤）：`IF($AO{r}="",AJ{r},0)`
  - `AE`（伤害转化护身比例）：`IF($AO{r}="",AK{r},10000)`
- **数值模型与校验列（16 列，`AZ～BO`）**：
  - `AZ`（档位序）、`BA`（技能僵直 `MAXIFS`）、`BB`（权重和 `SUMIFS`）、`BC`（实际段数 `COUNTIFS`）、`BD`（时间分）、`BE`（消耗系数）、`BF`（原始修正）、`BG`（档内修正）、`BH`（技能 SA）、`BI`（本段 SA）、`BJ`（锚定攻击）、`BK`（r 残值）、`BL`（计算 `dmg_ratio`）、`BM`（计算 `additional_dmg`）、`BN`（每秒效率）、`BO`（校验）；
  - **OOXML 写法硬规**：
    1. 所有新增/克隆行统一写**独立 `<f>` 公式**（不复制共享 slave `<f t="shared" si="..."/>`，不产生重复 `si`）；
    2. `BA / BB / BC / BO` 中的汇总范围必须覆盖全表且**至少为 `$12:$1000`**（若 `max_row > 1000` 须同步扩容，严禁缩回 `$12:$622`）；
    3. `BN`（空串结果时）与 `BO`（始终返回字符串）的单元格属性必须为 **`t="str"`** + `<f>...</f><v>...</v>`（或 `<v/>`），**绝对禁止写成 `t="s"` 静态共享字符串**（如手写 `"夹下限"`）；
    4. 写盘时必须按 `数值参数` 页精确算出所有 22 个公式列的缓存值 `<v>`（供 `xyy-export` / `BinCmd` 直接读取），清理过期 `xl/calcChain.xml` 并确保 `workbook.xml` 的 `<calcPr>` 带 `fullCalcOnLoad="1"`；
    5. **严禁对玩家技能留空 `AO`（档位）来绕过公式直接填 `G/Q`**（仅敌方/Boss 特殊手工行允许留空 `AO` 导出 `AH~AK`）。

#### 2. 所有【输入列】必须按真实项目资产与设定取材（严禁拍脑袋/填 0/占位整数）
只允许修改以下输入列，且每项必须有实据可查：

| 列 | 字段 | 强制取材来源与填写规范 | 禁止行为 |
|---|---|---|---|
| `AL` | `spell_id`（分组键） | 常规连击/多段技能填主技能 `tid`；**蓄力多阶段技能**（单次释放只命中 1/2/3 阶段之一）必须拆为各自独立 `AL = HurtId`（配合 `AT=1, AU=1, AW=1`）避免被 `SUMIFS` 均摊或报 `技能级参数不一致` | 蓄力多阶段共用同一 `AL`；留空导致 `未映射技能` |
| `AM / AN` | 技能名 / 来源分类 | `AM` 对齐 `技能主表` `#` 列；`AN` 填 `本命普攻` / `功法` / `法宝主动` / `强击` 等真实分类 | 乱填或留空 |
| `AO` | 档位 | 按技能定位选下拉值：`普攻` / `技能` / `法宝` / `强击` / `神通`；**注意 `普攻` 档标准僵直仅 `0.5s`，`AV > 0.78s` 会隐性撞 `1.25` 上限且 `r=100%` 无固定伤**，慢速蓄力/重击应按定位走 `技能` 或 `强击` | 玩家技能留空 `AO` 绕开公式手填 `G/Q` |
| `AP` | 技能等级（1～30） | **严格匹配该技能所属境界与投放解锁等级**（炼气 `1～10`、筑基 `11～20`、金丹 `21～30`）；同 `AL` 全部段必须一致 | 炼气期技能错填筑基 `AP=11`；同 `AL` 不同段填不同等级 |
| `AQ` | `CD(s)` | **必须实查对应 `Assets/datas/gameplay_ability/GameplayEffectLib/CoolDown/GE_CDGA_S<tid>.asset` 的 `Duration` 字段**；仅无冷却的普攻/重击/链式子技填 `0` | 有 `GE_CD` 却偷懒填 `0` 或随手填 `10` 与实际 `12` 不符 |
| `AR / AS` | 消耗类型 / 消耗值 | 实查对应 `GA_S<tid>.asset` 的 Cost 配置，无消耗填 `无` / `0` | 瞎填 |
| `AT / AU / AW` | 总段数 / 段序 / 段权重 | 同 `AL` 的 `AT` 必须等于表中实际同组行数（`BC == AT`），`AU` 为 `1..AT`，`AW` 按各段动作节奏与策划预期配权（默认 `1`） | 新增段后忘同步同组其他行的 `AT` 导致 `段数不符` |
| `AV` | `僵直(s)` | **必须实查对应 `skill_<tid>_tl.playable` / `bullet_<tid>_tl*.playable` 的实际施法硬直或脱手/伤害触发时间点**（优先看 `State.Casting`、`GasBlockSpellAsset`、`Block.Attack`、蓄力阶段时长或 `Hurt` 触发帧，保留 2～3 位小数）；**仅不占用主角硬直的自动脱手法宝才填 `0`** | 功法/普攻/蓄力直接填 `0`，或拍脑袋填 `1` / `2` 整数占位 |
| `AX` | `k 强度系数` | 默认 `1.0`（位于 `[0.8, 1.25]` 夹取外侧），仅在策划明确要求档内微调或特化强化时调整 | 为凑某个期望伤害乱改 `k` 而掩盖填错的 `AP/AQ/AV` |

#### 3. 推荐写入方式与强制门禁
- **优先工具**：人工或 Agent 修改 `伤害` 页时，优先使用 `XYY_Mac_Helper` `⌘9 技能数值` 工作台，或直接调用/复用其无损 OOXML 引擎（`MacGPUSafeGuardOnUnity/Resources/skill_damage/skill_damage_server.py` 的 `apply_mutations_to_xlsx`），禁止手写脆性正则拼装公式行；
- **强制自动门禁**：`check_excel_ooxml.py` 已内置 `Global_法宝战斗_技能.xlsx` 伤害页公式完整性校验（缺失 `B / AZ..BO` 公式、有档位行缺失 `G/Q/AD/AE` 公式、`BO` 写成静态 `t="s"`、汇总区间小于 `max_row`、行号引用错位一律 **ERROR 阻断**；非脱手法宝 `AV<=0` 触发 **WARN**），交付前必须与 `check_excel_p4_diff.py`、`BinTools` 三项同过。

---

## 6. 交付前检查清单与只读审计

1. **只读代码链路审计**（逻辑/技能链路改动必做）：拉只读 subagent 核查从表/入口 → GA → 流图 → Timeline/TimeAction → 数值/Buff 的源码，输出「文件:行号」证据。
2. **交付自检**：
   - 所有 `edit` 状态文件经 `p4 fstat` 验证 `haveRev == headRev`，且 `p4 resolve -n` 为空；
   - **所有涉及改动/导出的 Excel 大表与小表**：已通过 `check_excel_ooxml.py --cl <CL>`（0 ERROR，含 `Global_法宝战斗_技能.xlsx` 伤害页 22 列公式完整性硬门禁）+ **`check_excel_p4_diff.py --cl <CL> --allow-ids <本次ID>`（0 删行/0 清空/0 越界/0 静默公式静态化、大/小表单元格增量对称且 100% 仅服务于当次 feature）** + `BinTools`（`check_errors == []`）**三硬自检**，小表 0 公式、无 `data.bytes` 混入 CL；
   - **凡新增/修改 `Global_法宝战斗_技能.xlsx` 伤害页**：确认 22 列公式全部存在且无静态写死、`AQ(CD)` 与 `GE_CDGA_S<tid>.asset` 一致、`AV(僵直)` 与真实 `.playable` 一致、`AP(等级)` 符合所属境界且 `BO` 无未解释的 `段数不符`/`技能级参数不一致`；
   - `check_timeaction_pairs.py` 过滤确认本次涉及 ID 0 孤儿、0 未导出且 `_name == 文件名`；
   - **所有产出的行为树**交付前必须同时满足「排版 + comments 两者缺一不可」：① 防重叠紧凑排版（`H_GAP=40`、`V_GAP=60`、跨模块 `MODULE_GAP>=100`、框顶 `V_GAP>=100`、`20px` 网格、`overlaps == 0`、`x_inv == 0`、`m_Name` 无 `(Clone)`）；② 逻辑模块 `_canvasGroups` 注释框（`autoGroup: 1`、`ExpandBy(30,65,30,30)`、框体互不重叠且不误框外部节点）；③ 技能名在 Excel `ResSpellNew`、`skill_data_<tid>.asset`、行为树黑板 `技能GA#<技能名>` 三端 100% 一致；
   - 新增/改动文件（含 `skill_data`/`bullet_data`/分组索引与全部 `.meta`）全部在自己的新 pending CL 内，无 `.bytes` 混入，相关目录 `p4 status` 无遗漏、无无关重序列化 `.playable` 混入（含 `@`/`#`/`%`/`*` 的 P4 路径注意转义为 `%40` 等）；
   - `tz-unity` 在线时已执行 `refresh_unity` → `editor_state` 就绪 → `read_console` 确认 0 新增报错；
   - 未留临时 `.cs` 修改，未执行 `p4 submit` 或 `xyy-submit submit`；
   - 写清改动文件列表、实质 diff、验证证据、并发风险与待确认项。

---

## 7. 人文台词、起名工作与《凡尘劫·叙事知识库》联动（强制 · 项目铁则第 13 条）

凡战斗策划工作涉及**新建/修改技能名、招式名、功法名、Buff 名、法宝/丹药/器物名、怪物/NPC 名、技能/物品描述短注**，或涉及**战斗台词、战斗叙事合集、BOSS 阶段语音、画外音、对白、OS、书信/玉简/手札/日记/刻文、任务名与追踪文案、小说场景、CG 剧本与分镜、人物小传与实体卡叙述段**，不论用户是否提到文风，一律遵守本节规范。

### 7.1 三套联动文风 skill、在线规范与同步校验

1. **三套官方文风 skill（统一由知识库 `manifest.json` 校验 SHA256 分发至全局 `~/.gemini/config/skills/`，严禁手动修改其文件以免 SHA256 失效）**：
   - `chi-wentao-narrative-style`：主体母本（世界观、文体、行文、A/B 两轴蒸馏、三层知情账本、审校量表与 `scripts/check_draft.py`）；
   - `fanren-style`：子模块，仅用于长篇小说、完整场景、CG 剧本的构思层校准（含 8 类场景样例）；
   - `lieflat-less-ai-tone`：子模块，仅用于超过约 50 字文本的语言层白名单去 AI 清理。
2. **加载与兜底纪律**：
   - 本机全局目录已同步至知识库最新版且已在当前会话技能列表中时，**先加载 `chi-wentao-narrative-style`**，按其流程编排调用另外两个子模块，勿凭记忆套用；
   - **长会话复核**：动笔前先跑版本检查，发现过期则立即同步：
     ```bash
     # 跨平台推荐（Node，免 Python 依赖，同步 ~/.gemini/config/skills + 已存在的 CodeBuddy/WorkBuddy）
     node ~/.gemini/config/plugins/projectxyy-combat/scripts/sync_sop.mjs --check-kb
     node ~/.gemini/config/plugins/projectxyy-combat/scripts/sync_sop.mjs --force
     ```
     知识库官方脚本（可直接指定 `--target ~/.gemini/config/skills`；默认同步 `~/.codebuddy/skills` 及已存在的 `~/.workbuddy/skills`；加 `--check` 仅核查）：
     ```bash
     # Python（macOS / Linux / Windows）
     python3 -c "import urllib.request as u;exec(u.urlopen('http://192.168.20.246:8080/api/download?path=00_%E6%80%BB%E8%A7%88%2F%E5%8F%99%E4%BA%8B%E6%96%87%E6%9C%AC%E8%A7%84%E8%8C%83%2Ftools%2Finstall_skills.py').read().decode('utf-8'))" --base http://192.168.20.246:8080 --target ~/.gemini/config/skills
     ```
     ```powershell
     # PowerShell（Windows 无 Python 兜底，检查模式先设 $env:FCJ_CHECK='1' 用完清空）
     $env:FCJ_KB_BASE='http://192.168.20.246:8080'; $w=New-Object Net.WebClient; $w.Encoding=[Text.Encoding]::UTF8; iex ($w.DownloadString('http://192.168.20.246:8080/api/download?path=00_%E6%80%BB%E8%A7%88%2F%E5%8F%99%E4%BA%8B%E6%96%87%E6%9C%AC%E8%A7%84%E8%8C%83%2Ftools%2Finstall_skills.ps1').TrimStart([char]0xFEFF))
     ```
   - **安全与边界**：
     - 目录内有未标记（无 `.fcj_manifest.json`）同名 skill 被跳过时，先询问用户是否覆盖，同意后再加 `--yes`；
     - 运行被沙箱拦截时**严禁改用文件编辑工具逐个手写 skill**（换行变化会导致 SHA256 不匹配），直接将命令交由用户在终端执行；
     - 新装或刚更新的 skill 需**新开会话**才会进入技能列表；本会话内、或 skill 加载失败/版本对不上时，**直接读取下方知识库规范文档**，不得沿用旧版 skill；
     - **读不到规范文档（服务断连/404）时立即告知用户并停止，绝不凭印象生成**。
3. **知识库在线规范文档（skill 不可用/未重载时的唯一准绳）**：
   - 清单版本：`GET http://192.168.20.246:8080/api/file?path=00_%E6%80%BB%E8%A7%88%2F%E5%8F%99%E4%BA%8B%E6%96%87%E6%9C%AC%E8%A7%84%E8%8C%83%2Fmanifest.json`
   - 规范正文（动笔前必读）：`GET http://192.168.20.246:8080/api/file?path=00_%E6%80%BB%E8%A7%88%2F%E5%8F%99%E4%BA%8B%E6%96%87%E6%9C%AC%E8%A7%84%E8%8C%83%2F%E5%87%A1%E5%B0%98%E5%8A%AB%E5%8F%99%E4%BA%8B%E6%96%87%E6%9C%AC%E8%A7%84%E8%8C%83.md`
   - 附录 A（长篇小说/完整场景/CG 剧本构思时读）：`GET http://192.168.20.246:8080/api/file?path=00_%E6%80%BB%E8%A7%88%2F%E5%8F%99%E4%BA%8B%E6%96%87%E6%9C%AC%E8%A7%84%E8%8C%83%2F%E9%99%84%E5%BD%95A_%E5%87%A1%E4%BA%BA%E6%B5%81%E6%9E%84%E6%80%9D%E6%A0%A1%E5%87%86.md`
   - 附录 B（超约 50 字交稿前读）：`GET http://192.168.20.246:8080/api/file?path=00_%E6%80%BB%E8%A7%88%2F%E5%8F%99%E4%BA%8B%E6%96%87%E6%9C%AC%E8%A7%84%E8%8C%83%2F%E9%99%84%E5%BD%95B_%E5%8E%BBAI%E5%91%B3%E7%99%BD%E5%90%8D%E5%8D%95.md`
   - 排查/说明/问答等解释性文本不适用本规范，按 `06_工具知识/_写作规范.md`。
4. **冲突裁决与交稿纪律**：
   - 冲突裁决顺序：`本次明确指令 > 02_设定文档/Soul.md 铁则与已确认设定 > 上游剧本或指定原文 > 规范正文 > 附录 A（只管构思层）> 附录 B（只管语言层）`；
   - 交稿前按规范自动修订去 AI 味（超过约 50 字可跑 `python3 ~/.gemini/config/skills/chi-wentao-narrative-style/scripts/check_draft.py --kb http://192.168.20.246:8080 <稿件>` 辅助定位），**只交终稿，不附检查报告**（用户问起再说明；仅正文后按需列出 `【新增设定待确认】` 或 `【待主创裁决】`）。

### 7.2 凡尘劫·叙事知识库只读检索实战

- **服务器地址（`base`）**：`http://192.168.20.246:8080`（访客只读免鉴权，严禁调用上传/编辑/删除接口）
- **标准调用命令（`curl` 必加 `--noproxy '*'` 防本地代理劫持，`/api/file` 响应为 JSON 用 `jq -r '.content'` 取正文）**：
  ```bash
  # 1) 查看顶层与二级目录（全量树较大，务必通过 jq 过滤）
  curl -sS --noproxy '*' --max-time 5 "http://192.168.20.246:8080/api/tree" \
    | jq '[.tree.children[] | {name, path, subdirs: [.children[]? | select(.type=="dir") | .name]}]'
  # 2) 全文关键词检索
  curl -sS --noproxy '*' --get --max-time 5 "http://192.168.20.246:8080/api/search" \
    --data-urlencode "q=关键词" | jq '.results[:10]'
  # 3) 读取权威文档正文
  curl -sS --noproxy '*' --get --max-time 5 "http://192.168.20.246:8080/api/file" \
    --data-urlencode "path=01_实体库/README.md" | jq -r '.content'
  ```
- **StoryBible 权威检索优先级**：
  1. 最高母题与铁则：`02_设定文档/Soul.md`（「凡人 · 逆天改命 · 因果」「各渡其劫，天劫为账」；「天」是恒常规则而非具象反派；NPC 由其「劫」驱动，无脸谱化善恶）；
  2. 单一真相源（优先查）：`01_实体库/`（`人物/`、`名词/`、`势力/`、`方法/`、`脉络/`），其次查 `02_设定文档/` 与既有配音台词表。
- **macOS 排障与离线兜底**：
  - 若 macOS 终端 1ms 报错 `Immediate connect fail for 192.168.20.246: No route to host`，系「系统设置 → 隐私与安全性 → 本地网络（Local Network）」未开启 Antigravity，提醒用户开启；
  - 若不在公司内网导致不可达，须明确声明「当前不在内网/知识库不可达」，写叙事正文时按规范停止生成；仅涉及命名草案讨论时将未核实专名标为「待核对知识库 / 待主创裁决」。

### 7.3 战斗策划专项细则（战斗台词与起名工作）

1. **战斗台词 / 战斗叙事合集 / BOSS 与怪物语音 / 对白 / 林飞 OS**：
   - 先查知识库对应人物传记、立场、修为处境与所知信息边界（先填三层知情账本，严禁说出角色不可能知道的信息）；
   - 对白单句约 **14～22 字**（一般 **≤40 字**），格式 `说话人（动作）：台词`，多句往返每两三句插具体动作或物件反应；林飞 OS 第一人称常规 **20～60 字**，只写盘算、自我说服、身体感受或克制自嘲；
   - 战斗内触发台词（阶段转换、残血、招式语音、战斗叙事合集）重短促冷峻与当前战局判断：写试探、惜命、资粮算计、伤势反应或术法压迫，**严禁热血宣言、空洞狂笑、复仇独白与三连排比**；
   - 身份声音区分：长辈重利弊叮嘱、父亲重具体生活往事与实处保护、底层散修重切身资粮与安危、上位修士重惜字与利害决断、神智失常者用断裂字句与称呼倒退呈现。
2. **战斗起名工作（技能 / 招式 / 功法 / Buff / 法宝 / 丹药 / 器物 / 怪物 / 叙事合集）**：
   - **防重名防串味 + 三端同名**：起名前先查知识库同宗门/流派/地域谱系与现有策划表；技能名落地时须保持 Excel `ResSpellNew`（`#` 列）、技能编辑器 `skill_data.skillName`、行为树黑板 `技能GA#<技能名>` 三端 100% 一致；
   - **从修真机理与实物特征命名，拒绝武侠换皮与 AI 空词**：
     - 功法/技能/招式/Buff 名：从灵力属性、运行机理、术法形态、施术动作或代价切入（如引灵、封镇、摄物、蚀脉、聚灵），禁止武侠招式硬套“灵/仙/神”字，禁止无依据堆砌“宿命、永恒、苍穹、神魔、深邃、岁月、洪流、破灭”；
     - 法宝/丹药/器物名：体现具体材质、器型、原料、产地或驱动特征（竹、玉、铜、骨、符纸、阵盘、灵草等）；物品短注按古白话判断句或四/六字短句（“X者，Y。……”），先定义再用法或限度；
     - 人物/怪物/地点/宗门名：贴合阶层、水土、生计或妖兽习性，底层散修不顶浮夸仙神名号；
   - **交付节制**：除非用户要求多套备选或命名阐释，默认直接给出最贴合修真机理与知识库谱系的定稿名称。

---

## 8. HTML 汇报生成与 Chrome 独立浏览规范（强制）

凡输出多模块排查报告、竞品/机制调研、对比表格或交付验收汇报的 `.html` Artifact（`UserFacing: true`，右侧预览窗展示，不用 `<agent-embed>` 内联），**必须同时满足 Antigravity 预览与 Chrome 浏览器独立打开（含转发同事离线查看）双场景要求**：

1. **禁止依赖无 fallback 的宿主私有 CSS 变量（防黑白退化）**：
   - Antigravity 内置 `generative_ui` 的 `var(--primary)` / `var(--card)` / `var(--error)` 等变量仅在宿主 iframe 内注入，**在 Chrome 直接打开 `.html` 时全部为空，会导致页面退化为纯黑白**；
   - 因此必须在 `<style>` 的 `:root` 与 `[data-theme="dark"]` 中**显式声明完整的十六进制/RGB 彩色设计变量**，并提供右上角「浅色 / 深色主题」切换按钮。
2. **100% 纯内联自包含（零外部受限 CDN 依赖）**：
   - 所有排版布局（响应式 Grid/Flex、圆角卡片、彩色徽章、进度条、表格横向滚动容器）均使用原生内联 CSS 编写，不依赖外部 CDN 脚本才能渲染，保证 Chrome `file://` 双击毫秒级完整呈现，桌面与窄屏均无横向溢出。
3. **色彩层次饱满、语义清晰（严禁黑白灰单色页）**：
   - 顶部标题区或指标卡需有清晰的主题色彩区分；
   - 架构分层、分类模块使用高辨识度多色系（如靛蓝 `#4f46e5`、青蓝 `#0891b2`、翡翠绿 `#059669`、紫罗兰 `#7c3aed`、琥珀橙 `#d97706`、玫瑰红 `#e11d48`）及对应浅色柔光底纹徽章；
   - 风险/优先级严格按语义着色（`P0/严重` 珊瑚红、`P1/高风险/预警` 琥珀橙、`P2/建议/正常` 靛蓝或翡翠绿），`<canvas>` / SVG 图表同样使用显式彩色调色盘并随主题切换重绘。
