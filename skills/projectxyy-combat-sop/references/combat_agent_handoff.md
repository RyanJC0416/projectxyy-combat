# ProjectXYY 策划侧 AI 接手指南

> **读者：接手的 AI Agent。**
> 本文记录「策划在《逍遥游》项目里用 AI 改战斗内容」链路上**已经实跑通的做法**和**踩过的坑**。
> 前提：我是策划，改动只做本地验证，最终由程序接手正式实现 —— 这个前提决定了下面所有「不许做什么」。
>
> 最后核对：2026-11-23（原版 11-21 被工作区清理删过一次，本版为重建并补充；2026-12-04 修正与现役规则冲突的条目）。
> **注意**：本文件为深层历史参考与脚本源码备份；Mac 平台工作流（`XYY_Mac_Helper v2.14.1`、`xyy-export`、`xyy-submit`）、`tz-unity` MCP 及最新 SOP 请以同插件的 `SKILL.md` 与 `rules/AGENTS.md` 为准。
> 路径/字段若与当前源码不一致，**以你读到的源码为准**，并回来更新本文。

---

## 0. 三十秒版

| 我要做的事 | 走哪条路 | 一句话 |
|---|---|---|
| 改 / 建行为树 | **本文件 §3（自包含，含执行器源码）或 `tz-unity` `bt_*` MCP** | 写 JSON → `Temp/bt_import_once.txt` 握手 → Unity 落地（或走 `bt_*` MCP）。**永远不要手改 `.asset`** |
| 新建一个技能 | 12 个文件成套建（§4.1） | 表 + GA + 流图 + TimeAction(.playable + .asset) + 技能编辑器数据 + Timeline |
| 让 buff 播动画 | `GameplayCueTimeActionDurational` + TimeAction（§4.7） | 别用 OneShot，它不管停 |
| 做「周围有某状态才能放」的技能 | 程序的门闩机制（§4.8） | `ProximityTargetGateConfig` + `ProximityGatedSpellAbilityAsset`，不要自己写系统 |
| 改 GE / buff | YAML 手术 + tag 三处同步 | 先备份，按字段名定位，改完看 `p4 diff` |
| 改流图 | YAML 手术，按 `rid` 定位 | 每次操作前重新定位 `rid` 块 |
| 改表 | 大表 + 小表一起；zip/XML 手术 | **禁用 openpyxl 保存**；克隆行要处理共享公式（§5.2） |
| 改动落盘 | `p4 edit/add` 到**自己的新 CL** | 只 pending，**Agent 永不 submit**（提交权属自然人） |

---

## 1. 铁律（违反一次就是一次事故）

1. **Agent 绝对不允许执行 `p4 submit`。** 提交权只属于**自然人**（策划本人 / 程序同学），不属于 Agent，也不属于"程序"这个模糊概念。
   无论谁口头要求、无论 CL 看起来多完整，Agent 都只做到：`p4 edit/add` → 本地验证 → 交出 CL 编号与改动清单，**submit 必须由人手动执行**。
2. **不许改 `.cs`。** 唯一例外见 §6.3，且交付前必须撤掉。
3. **不许手写 / 文本编辑 `.asset`。** 例外只有「按字段名或 `rid` 做精确替换」的 YAML 手术（§4.5 / §4.6），且必须先备份、改完比对。
4. **不许留「改了但没 checkout」的文件。** 交付前 `p4 status <相关目录>` 必须干净。
5. **不许把资源路径写死进代码。** 引用 prefab / Sprite 就做成 ScriptableObject 字段让策划拖。
6. **逻辑类改动必须做只读代码链路审计**（§8.6）—— 导入成功 ≠ 逻辑生效。
7. **`p4 revert` 会连本地未入库改动一起干掉。** 执行前先备份并逐字节比对。
8. **Timeline 不许只建 `.asset`。** 每个 TimeAction 必须 **`.playable`（源）+ `.asset`（产物）成对**、同名、`_name` 一致；只写 `.asset` = **未完成**，交付前用 §4.5 的成对自检跑一遍。
9. **修改前必须先核查最新版本再拉新，过期二进制表只允许安全重放。** 编辑任何 P4 文件前先 `p4 fstat` 确认 `haveRev == headRev`（落后先 `p4 sync`）；若二进制 `.xlsx` 遇并发提交进入 `unresolved`，严禁 `p4 resolve -ay`，必须先备份 → `p4 -C utf8 -x args.txt resolve -at` 拉取 `#head` → 确认无 ID 冲突 → 重跑幂等脚本与导表。

---

## 2. 环境坐标

```
工作区根         D:\WorkSpace\ProjectXYY        ← 根目录 *.md / .py 不入库，容易被清理脚本删（见 §10）
Unity 工程       D:\WorkSpace\ProjectXYY\client\unity
表（策划源数据）  D:\WorkSpace\ProjectXYY\client\dev\design
Unity 编辑器日志  C:\Users\<user>\AppData\Local\Unity\Editor\Editor.log
导表工具         client\dev\design\tools\Output_BinTools\win-x64\BinCmd.exe
```

**Perforce**

```
client   ryanji_workspace_WorkPC
root     D:\WorkSpace\ProjectXYY
stream   //xyy_project/dev_design
```

- **中文路径**：直接传 `p4` 会被 Git Bash 转 GBK → 写 UTF-8 参数文件，`p4 -C utf8 -x args.txt <cmd>`。
- **建 CL**：`p4 change -i < spec`，分隔符必须是**真 tab**（python 写文件用 `chr(9)`，不要 `\t`）。
- ⚠️ **`p4 change -i` 的 spec 里如果不带 `Files:` 段，会把该 CL 里所有文件移出到默认 CL**（本项目踩过）。改描述的正确姿势：`p4 change -o <CL> > f` → 只替换 Description 段 → 回灌；或事后 `p4 reopen -c <CL> <files>` 补回。
- `p4 status` 全树会超时 → 必须限路径。

---

## 3. 行为树（NodeCanvas）

> 本章**自包含**：执行器源码、JSON 约定、落盘 API、误判坑、兜底脚本全在下面，不需要另外打开任何文件。
> 内容与 skill `unity-nodecanvas-bt` 的 `references/bt_quick.md` 同源；两者冲突时以本仓库实测为准。

**一句话铁律**：资产只能由 Unity / NodeCanvas 生成 —— 我产出 JSON，交给 Unity 的 `SaveSerializedJsonData` 落盘；**不要手写 `.asset`，不要用 `Graph.Deserialize` 判成功**（本项目它是空实现 `_ = serializedGraph; return true;`）。

---

> 这一份文档足以在一台**全新的电脑**上建立可跑通的行为树工作流，不需要打开任何其他文件，也不需要事先存在本仓库的任何脚本。
> 只在想追"为什么这么定"时，才去看 `bt_sop.md`（背景与实测对照）。

---

### 0.0 从零建立工作流（一次性，约 10 分钟）

照着走完这 6 步，你的机器上就有了完整闭环。每步都有**验收标准**，不通过就别往下走。

| # | 动作 | 验收标准 |
|---|---|---|
| 1 | 确认 Unity 工程路径，以及任意一张已存在的行为树 `.asset` | 拿到真实路径，如 `.../Assets/design/.../bt_xxx.asset` |
| 2 | 把 §8.1 的源码存成 `<项目>/Assets/Editor/BtJsonImportWatch.cs` | Unity 编译无报错（Console 干净），等 15~20 秒 |
| 3 | **资产 → JSON**：写 `Temp/bt_import_once.txt`（§2 Step 5 格式），第 3 行写 `export` | `Temp/bt_import_result.txt` 出现 `OK 导出 节点 N`，且 json 已生成 |
| 4 | **JSON → 资产**：把 json 里某个 `timeout._value` 临时改个值，再写触发文件（`import`） | result 出现 `OK N -> N` |
| 5 | **回归验证**：再 `export` 一次到另一个文件，与第 4 步前的 json 做 diff | 只有你刚改的那个字段变了（其余 0 差异） |
| 6 | 把 json 副本挪到 `Assets/` 之外当工作区（§2 Step 2） | — |

**第 4、5 步都通过 = 工作流成立。** 之后所有行为树任务都走 §2。

---

### 0.1 三条铁律

1. **资产只能由 Unity 生成。** 我产出 JSON，交给 Unity 落盘；不手写 `.asset`。
2. **禁止**手写/文本编辑 `.asset`；**禁止**用 `Tools/AI-BehaviourTree-Generator/json_to_asset*.py`（实测：`_nodes` 34/75、RID 29 位溢出 Int64、黑板被清空）。
3. **禁止**用 `Graph.Deserialize` 的返回值判断导入成功 —— 有的项目（含本仓库）它是空实现（`_ = serializedGraph;` 后 `return true`），**永远"成功"**。

---

### 1. 先判定任务类型（30 秒）

| 任务 | 走法 |
|---|---|
| 只是看 / 排障 | `bt_outline.py <asset>` 或 `bt_json_tool.py outline <json>`（没有脚本用附录 A.2） |
| **要改 / 要建** | §2 标准流程 |
| 审计 / 解释 / 运行期诊断 | 有 MCP 就用 `bt_audit` / `bt_explain`；取不到不影响改树 |

> 「用户说开了 MCP」≠ 工具进了本会话索引，必须 `ToolSearch` 实测。

---

### 2. 标准流程（改树 / 建树）

#### Step 0 — 找到目标资产与 JSON（不要假设路径）

```bash
# 1) 按资产名找
find <UnityProject>/Assets -name "bt_xxx.asset"
# 2) 只有编号不知道名字 → 反查引用
grep -rl "bt_2000190" <UnityProject>/Assets --include="*.asset" | head
# 3) 找配套 JSON（本项目约定放在同级 json/ 目录，但别的项目不一定）
find <UnityProject>/Assets -name "bt_xxx.json"
```
没有 JSON → **先用 `export` 模式导出**（Step 5 的标记格式 + 第 3 行写 `export`），这是唯一可靠的"资产→JSON"方式。

#### Step 1 — 拿基线 JSON 并验它

先 `verify`（基线本身要"通过"），再看 mtime —— 它是**导出产物**，比上次改动新说明被打回过，重新确认内容。

#### Step 1.5 — 新建一张树（没有基线时）

**不要用 `cp` 复制 `.asset`** —— 外部拷进 `Assets/` 的文件 Unity 不认识（不生成 `.meta`，`AssetDatabase.LoadAssetAtPath` 拿不到），实测等 60 秒也没用。

用执行器的 `clone` 模式（内部是 `AssetDatabase.CopyAsset`，Unity 自己分配新 guid）：
```
第 1 行：源资产    Assets/design/.../bt_2000190_Common.asset     ← 找一张同类型的当基线
第 2 行：新资产    Assets/design/.../bt_9999999_Test.asset
第 3 行：clone
```
然后 `export` 新资产 → 得到 JSON → 按 §3 改或整棵重写 → `import` 回去。用完 `delete` 收拾干净。

> **MCP 可用时**的另一条路：`bt_begin_edit(create_new)` → `bt_create_from_spec` → `set_graph_parent_blackboard` → `bt_audit` → `bt_commit_edit`。
> spec 最小骨架见下（`node_bb_parameters` 必须是**字典不是数组**；BBParameter 字段放 `node_bb_parameters`、普通字段放 `node_fields`，放反 → `field_is_bb_parameter`）：
> ```jsonc
> { "spec_version": 1,
>   "graph": { "graph_key": "Assets/…/bt_x.asset", "asset_path": "同上",
>              "name": "bt_x", "type": "NodeCanvas.BehaviourTrees.BehaviourTree" },
>   "blackboard": { "identifier": "Graph", "variables": [] },
>   "root": { "logical_id": "r0", "type": "NodeCanvas.BehaviourTrees.Sequencer",
>     "children": [ { "logical_id": "a0", "type": "NodeCanvas.BehaviourTrees.ActionNode",
>       "task": { "type": "Summer.AI.AiCastGASAbility", "parameters": [
>         { "name": "AbilityAsset", "bb_parameter": { "use_blackboard": true, "name": "技能 GA#X" } } ] } } ] } }
> ```

#### Step 2 — 复制到 `Assets/` 之外再改

```bash
cp <project>/.../json/xxx.json <工作目录>/xxx.<时间戳>.json
```
之后只改这份。`Assets/` 里的副本随时会被导出覆盖（实测两次）。

#### Step 3 — 改（写脚本，不手点）　结构约定见 §3。

#### Step 4 — 校验

```bash
python bt_json_tool.py verify <json>          # 必须「结论：通过」
```
没有这个脚本 → 用 **附录 A.1** 的 25 行兜底版本，检查项完全一致。

#### Step 4.5 — ⚠️ 备份（不可跳过）

```bash
cp <asset>      <工作目录>/xxx.asset.bak.<时间戳>
cp <asset>.meta <工作目录>/xxx.asset.meta.bak.<时间戳>
cp <json>       <工作目录>/xxx.json.bak.<时间戳>
```

**回滚方式**：把 `.bak` 拷回原位 → 回 Unity → `Ctrl+R`。没有备份就不要执行 Step 5。

#### Step 5 — 落盘（C0 编辑器内轮询导入）

写 `<项目>/Temp/bt_import_once.txt`（**放 Temp/**：不进资产管线、不进 P4 视野、Unity 重启自动清）：
```
第 1 行：资产路径    Assets/design/.../bt_xxx.asset        ← 相对项目根，也可绝对
第 2 行：JSON 路径    D:/.../xxx.1234.json                   ← 建议绝对路径
第 3 行：可选         import（默认） | export | clone | delete
```

| mode | 第 1 行 | 第 2 行 | 用途 |
|---|---|---|---|
| `import` | 目标资产 | JSON | 把 JSON 落到资产 |
| `export` | 资产 | JSON | 资产导出成 JSON |
| `clone` | 源资产 | **新资产** | **新建一张树**（Unity 分配新 guid） |
| `delete` | 资产 | 空 | 删资产（含 meta），清理测试用 |

**怎么触发**：
- **自动**：编辑器里每 0.5 秒检查一次标记 → 有就执行 → 删标记。**Unity 失焦也生效**，不用点窗口。
- **手动**：菜单 **Tools/NodeCanvas/应用 bt_import_once.txt**，不依赖轮询周期。
- **Play 阶段完全不生效**（方法第一行就是 `isPlayingOrWillChangePlaymode` 早退），跑游戏时零干扰。

结果文件：`<项目>/Temp/bt_import_result.txt`

| 结果 | 处理 |
|---|---|
| `OK <asset> 节点 51 -> 75` | 成功，进 Step 6 |
| `WARN … 节点数没变` | ①JSON 还是旧的 ②跑了旧程序集（改过 `.cs` 不足 20 秒）③本来就是等量替换 |
| `ERR 找不到资产` | 第 1 行路径错（必须 `Assets/` 开头，大小写敏感） |
| `ERR JSON 不存在` | 第 2 行路径错 |
| `ERR 反序列化异常` | 看 Unity Console 的 stack |

> 三条不生效的情况，都不是 bug：① Unity 在 Play 模式 ② 正在编译/导入资源 ③ Unity 进程没开。

#### Step 6 — 复核资产

```bash
python bt_outline.py <asset>     # 节点数 / 结构 / ShardBlackboardName
```
可选强验证：用 `export` 模式把资产导回 JSON，与 Step 3 的产物做 diff。
**预期结果：节点数/连线完全一致，语义零差异**；唯一允许的差异是 `_name` / `_tag` / `_comment` 这三个字段——
首次往返前它们是"省略（null）"，往返后变成"显式空串"。这是正常的，别当成丢数据。

#### Step 7 — 交付

报「通道 + 节点数变化 + 关键字段 + 待确认项」，**等用户确认再进版本管理**。
Perforce 规矩：新建 CL → 资产与 `.meta` 一起 checkout → 提交前让用户过目 → **revert 前先备份比对**。

---

### 3. JSON 关键约定（照抄导出原件最稳）

```jsonc
节点：{ "_UID":"<uuid4>", "_position":{"x":0.0,"y":0.0},
        "$type":"NodeCanvas.BehaviourTrees.Sequencer", "$id":"51" }
连线：{ "_sourceNode":{"$ref":"21"}, "_sourceNodeID":21,
        "_targetNode":{"$ref":"51"}, "_targetNodeID":51,
        "$type":"NodeCanvas.BehaviourTrees.BTConnection" }
```

- `$id` = **数组下标字符串**，必须与下标一致；连线没有 `$id`。
- `$ref` 与 `*NodeID` 双份表达，**必须一致**。
- ⚠️ **`_sourceNodeID: 0` 会被省略**（Newtonsoft 省默认值）→ 解析要兼容字段缺失，别当断链。
- **同一父节点的子节点顺序 = 连线在 `connections` 里的先后** → 「给某节点追加一个子节点」= 往 `connections` **末尾**加一条连线，老连线一条都不用改。
- 任务内联：`ActionNode._action` / `ConditionNode._condition`；装饰器参数与节点字段同级（`Timeout.timeout` + `_timeout_return`）。
- ⚠️⚠️ **外层 `$type` 和内层 task `$type` 缺一不可**。`Node` 是抽象类，反序列化靠元素自己的 `$type` 实例化：
  ```jsonc
  // ✅ 正确
  { "$type":"NodeCanvas.BehaviourTrees.ActionNode",       // ← 外层必填，漏了整棵树静默失败
    "_action":{"$type":"Summer.AI.AiAddBuffByTid","BuffTid":{"_value":100151}, ...},
    "_UID":"...", "_position":{...}, "$id":"75" }
  // ❌ 只写内层 → Exception: Cannot create an instance of an interface or abstract type for NodeCanvas.Framework.Node
  ```
  症状极具欺骗性：导入结果只报 `WARN 节点数没变`，资产体积却变大（`SetDirty+SaveAssets` 让 Unity 重排了 YAML）。
  **看到 `WARN 节点数没变` 立刻去 `Editor.log` 搜 `Exception`**，别猜。
- 空 BBParameter 是 `{}`；文件 **CRLF**；中文转义混排（`localBlackboard` 键原文、任务变量名 `\uXXXX`）是正常的，别"统一"。

---

### 3.1 注释框（canvasGroups）

```jsonc
"canvasGroups": [
  { "name": "护身法宝循环",
    "rect": { "xMin": 230.0, "yMin": 875.0, "xMax": 3890.0, "yMax": 1145.0 } }
]
```
- ⚠️ **JSON 里的 `rect` 是 `{xMin,yMin,xMax,yMax}`**，跟 `.asset`(YAML) 里的 `{serializedVersion,x,y,width,height}` **不是一回事**。写错不会报错，字段被静默丢弃、只剩 `name` —— 表现为"注释框在、但没有大小"。
- `color` 全 0 会被省略；`autoGroup` 只在**用户手动点 Autosize** 时才 `GatherAdjustAndFlushContainedNodes()` 收紧，**打开图时不会自动算** → 必须自己算包围盒。
- 项目约定：节点 rect 取并集后 `ExpandBy(30, 65, 30, 30)`（left, top, right, bottom；top 65 是给标题栏留的）。
- 节点实际 `rect = new Rect(_position.x, _position.y, size.x, size.y)`，`size` 随 `info` 文本变、离线算不准 → 用 `W≈200, H≈70` 估算，**宁可框松也不裁切节点**。

---

### 4. 坐标要重排时

```
叶子 x = 160 + k*180    y = 100 + depth*105
内部 x = min(子x) + 0.4*(max(子x) - min(子x))
```
```bash
bt_json_tool.py layout <json> --check     # 0 偏差才说明算法对得上
bt_json_tool.py layout <json> --apply     # 偏差大就只给新节点定位，别整树重排
```

> **没有这个脚本时**：坐标只影响图好不好看，不影响运行。给新节点随便写一组不重叠的坐标（如父节点 `y + 210` 往下排），导入后在 NodeCanvas 里手动整理即可，**不要为了排版去手改 `.asset`**。

---

### 5. 结构对 ≠ 树是对的（交付前必看）

1. **`Interruptor` 条件为真 = 打断并返回 Failure**，条件长期为真等于该分支永久关闭。
2. **`Filter` 限次 与 定时器 CD 是两套节奏语义**，混用会让"为什么这技能不放"极难查。
3. **状态机要收敛**：手工推演 60 秒 —— 有无死锁？有无一轮触发两次？有无永远到不了的状态值？
4. **时长从资产量**：`<skill>_tl.playable` 的动画轨，不要拍脑袋。
5. **孤立子图不是逻辑**：老树常有上百个不可达节点，`bt_outline.py` / 附录 A.2 会报出来。

---

### 6. 六个会让你误判的坑

1. 编辑器右键 **Import JSON 可能无效**（走空实现的 `Deserialize`），别引导用户去点；用 C0。
2. `json/` 下的文件是**导出产物**，会被覆盖 → 待导入 JSON 放 `Assets/` 之外。
3. 改过 `BtJsonImportWatch.cs` 要**等 15~20 秒**重编译再写标记，否则被旧程序集吃掉（表现：结果不是 `OK xx -> yy`）。
4. **Play 模式下不生效**（设计如此）—— 先停止运行再导；编译/导入资源过程中也不干活，等它结束。
5. `ShardBlackboardName` 丢了全盘垮（所有 `分组#变量` unresolved）—— 导入后必须复核这一行。
6. ⚠️ **JSON 里的 `localBlackboard` 会整体覆盖资产的本地黑板**（实测：写 `{"_variables":{}}` 导入后 `m_Keys: []`，原树的 `链编号`/`链进度` 直接没了）。
   所以**手工造 JSON / 大幅裁剪节点时，必须把原资产的黑板变量一起带上**；只用"导出→改→导入"就不会踩，因为导出里本来就有。

---

### 7. 交付话术

> 走 C0 触发式导入：`bt_xxx` 节点 51 → 75（6 处对峙 + 链编号 4→1）。`verify` 通过，`ShardBlackboardName` 保留。
> 待确认：① 6 处对峙位置对不对 ② 一轮 19.88s / 法宝占比 17.2% 是否可接受。

---

### 8. 环境自检（换机器必做；同工程内结论一致）

| # | 查什么 | 怎么查 | 不通过怎么办 |
|---|---|---|---|
| 1 | Unity 版本 & 工程能打开 | `ls <项目>/Assets` | 先让工程能编译通过，否则编辑器脚本不生效 |
| 2 | 执行器在不在 | `ls <项目>/Assets/Editor/BtJsonImportWatch.cs` | **没有是正常的**（它不是项目文件）→ 让 AI 按 §8.1 落地一份；有它才有菜单 `Tools/NodeCanvas/…` |
| 3 | 版本管理规矩 | `p4 info` / `git status` | 按各自规范（P4：新建 CL、整组 checkout、revert 前备份） |
| 4 | 布局算法对不对（可选） | `bt_json_tool.py layout <真实导出json> --check` | 非 0 偏差 → 只给新节点定位，不动老节点 |

> **本 P4 工程是同一个 NodeCanvas 改造版**，所以落盘 API 不需要判断：固定用 **A 版 `SaveSerializedJsonData`**。
> §8.2 只是留个依据，将来若升级 NodeCanvas 才需要回头看。

#### 8.1 执行器源码（**不是项目文件，要用时才落地**）

这一段源码不随工程走、也不需要入库。谁要用 C0 通道，就让自己的 AI 把下面这段**原样落地**成
`<项目>/Assets/Editor/BtJsonImportWatch.cs`，Unity 编译一次即可；**用完想删就删**，删了不影响任何已有资产。

```csharp
using System;
using System.IO;
using NodeCanvas.Framework;
using UnityEditor;
using UnityEngine;

/// <summary>
/// 行为树工具入口 —— 编辑器内轮询，**Play 阶段完全不生效**。
///
/// 标记：Temp/bt_import_once.txt（第 1/2 行 + 可选第 3 行 mode）
/// 结果：Temp/bt_import_result.txt
/// 两者都放 Temp/：不进资产管线、不进 P4 视野、Unity 重启自动清。
///
/// 四种 mode：
///   import（默认） 第1行=目标资产  第2行=JSON        把 JSON 落到资产
///   export          第1行=资产      第2行=JSON        把资产导出成 JSON
///   clone           第1行=源资产    第2行=新资产      新建一张树（复制基线，Unity 生成新 guid）
///   delete          第1行=资产      第2行留空         删除资产（含 meta）
///
/// 为什么还是轮询：外部文件要唤醒编辑器，只有轮询能做到"失焦也生效"。
/// 代价用三道闸门压掉：Play 阶段一个 bool 判断就返回；编译/导入过程中不干活；限流 0.5s。
/// </summary>
[InitializeOnLoad]
public static class BtJsonImportWatch
{
    private const string Marker = "Temp/bt_import_once.txt";
    private const string Result = "Temp/bt_import_result.txt";

    private static double _next;

    static BtJsonImportWatch()
    {
        EditorApplication.update += Tick;
    }

    private static void Tick()
    {
        // ★ Play 阶段（含切换中）：直接返回，不读盘、不判断、零开销
        if (EditorApplication.isPlayingOrWillChangePlaymode) return;

        // 编译 / 资源导入过程中不碰资产，避免半成品状态
        if (EditorApplication.isCompiling || EditorApplication.isUpdating) return;

        if (EditorApplication.timeSinceStartup < _next) return;
        _next = EditorApplication.timeSinceStartup + 0.5;

        if (!File.Exists(Marker)) return;
        try { Run(); }
        catch (Exception e) { Report("ERR 未捕获异常: " + e.Message); }
    }

    [MenuItem("Tools/NodeCanvas/应用 bt_import_once.txt")]
    private static void MenuRun()
    {
        if (!File.Exists(Marker)) { Debug.LogWarning("[BT导入] 找不到 " + Marker); return; }
        Run();
    }

    private static void Run()
    {
        string[] lines;
        try { lines = File.ReadAllLines(Marker); }
        catch (Exception e) { Report("ERR 读标记失败: " + e.Message); return; }
        TryDelete(Marker);

        var a = lines.Length > 0 ? lines[0].Trim() : string.Empty;
        var b = lines.Length > 1 ? lines[1].Trim() : string.Empty;
        var mode = lines.Length > 2 ? lines[2].Trim().ToLowerInvariant() : "import";

        switch (mode)
        {
            case "clone": DoClone(a, b); return;
            case "delete": DoDelete(a); return;
            case "export": DoExport(a, b); return;
            default: DoImport(a, b); return;
        }
    }

    // ---------------------------------------------------------------- 新建（复制基线）
    private static void DoClone(string srcAsset, string dstAsset)
    {
        if (string.IsNullOrEmpty(srcAsset) || string.IsNullOrEmpty(dstAsset))
        { Report("ERR clone 需要第1行=源资产、第2行=新资产"); return; }
        if (!srcAsset.StartsWith("Assets/") || !dstAsset.StartsWith("Assets/"))
        { Report("ERR clone 的两个路径都必须以 Assets/ 开头"); return; }
        if (File.Exists(dstAsset))
        { Report("ERR 目标已存在，先删或换名字: " + dstAsset); return; }

        var dir = Path.GetDirectoryName(dstAsset);
        if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir)) Directory.CreateDirectory(dir);

        if (!AssetDatabase.CopyAsset(srcAsset, dstAsset))
        { Report("ERR CopyAsset 失败: " + srcAsset + " -> " + dstAsset); return; }

        AssetDatabase.Refresh();
        Report("OK 新建 " + dstAsset + "（复制自 " + srcAsset + "）");
    }

    // ---------------------------------------------------------------- 删除
    private static void DoDelete(string asset)
    {
        if (string.IsNullOrEmpty(asset)) { Report("ERR delete 需要第1行=资产路径"); return; }
        if (!File.Exists(asset) && AssetDatabase.LoadAssetAtPath<Graph>(asset) == null)
        { Report("ERR 资产不存在: " + asset); return; }
        if (!AssetDatabase.DeleteAsset(asset))
        { Report("ERR DeleteAsset 失败: " + asset); return; }
        AssetDatabase.Refresh();
        Report("OK 已删除 " + asset);
    }

    // ---------------------------------------------------------------- 导出
    private static void DoExport(string assetPath, string jsonPath)
    {
        var graph = Load(assetPath);
        if (graph == null) { Report("ERR 找不到 Graph 资产: " + assetPath); return; }
        try
        {
            var json = graph.Serialize(null);
            File.WriteAllText(jsonPath, ParadoxNotion.Serialization.JSONSerializer.PrettifyJson(json));
            Report("OK 导出 " + jsonPath + " 节点 " + graph.allNodes.Count);
        }
        catch (Exception e) { Report("ERR 导出失败: " + e.Message); }
    }

    // ---------------------------------------------------------------- 导入
    private static void DoImport(string assetPath, string jsonPath)
    {
        var graph = Load(assetPath);
        if (graph == null) { Report("ERR 找不到 Graph 资产: " + assetPath); return; }
        if (!File.Exists(jsonPath)) { Report("ERR JSON 不存在: " + jsonPath); return; }

        var before = graph.allNodes != null ? graph.allNodes.Count : 0;
        try
        {
            // 本工程 NodeCanvas 是「序列化优化改造」版：Deserialize 被 stub 成空实现（恒返回 true），
            // 真正入口是 SaveSerializedJsonData，内部走 DeserializeFromJson + Validate + SelfSerializeJson。
            graph.SaveSerializedJsonData(File.ReadAllText(jsonPath));
        }
        catch (Exception e) { Report("ERR 反序列化异常: " + e.Message); return; }

        EditorUtility.SetDirty(graph);
        AssetDatabase.SaveAssets();

        var after = graph.allNodes != null ? graph.allNodes.Count : 0;
        Report(after == before
            ? "WARN " + assetPath + " 节点数没变（" + before + "），JSON 可能没生效"
            : "OK " + assetPath + " 节点 " + before + " -> " + after);
    }

    /// <summary>加载资产；找不到就先 Refresh 一次再试（新建/外部拷入的文件需要先被 Unity 导入）</summary>
    private static Graph Load(string assetPath)
    {
        if (string.IsNullOrEmpty(assetPath)) return null;
        var g = AssetDatabase.LoadAssetAtPath<Graph>(assetPath);
        if (g != null) return g;
        AssetDatabase.Refresh();
        return AssetDatabase.LoadAssetAtPath<Graph>(assetPath);
    }

    private static void TryDelete(string path)
    {
        try { if (File.Exists(path)) File.Delete(path); } catch { /* 下次覆盖即可 */ }
    }

    private static void Report(string text)
    {
        try
        {
            var dir = Path.GetDirectoryName(Result);
            if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir)) Directory.CreateDirectory(dir);
            File.WriteAllText(Result, text + "\n@" + DateTime.Now.ToString("HH:mm:ss"));
        }
        catch { /* 结果写不出来不影响导入本身 */ }

        if (text.StartsWith("OK")) Debug.Log("[BT导入] " + text);
        else Debug.LogWarning("[BT导入] " + text);
    }
}
```

> 存进去后 Unity 编译一次（等 15~20 秒）。之后**编辑器内每 0.5 秒检查一次标记，Play 阶段完全不跑**。
> 若编译报错说找不到 `ParadoxNotion.Serialization.JSONSerializer`（版本差异），把 `DoExport` 整个方法删掉并去掉 switch 里的 `export` 分支，导入/新建/删除都不受影响。

#### 8.2 落盘 API 的依据（**本工程已确定，不用查**）

**结论：这个 P4 工程里固定用 `g.SaveSerializedJsonData(json)`。**

依据（想复核时跑一次）：
```bash
find <项目>/Assets -name "Graph.cs" -path "*ParadoxNotion*"
grep -n "_ = serializedGraph;" <上面找到的 Graph.cs>
```
- 搜得到 `_ = serializedGraph;` → 就是本工程这个"序列化优化改造"版：`Deserialize` 是空实现，必须用 `SaveSerializedJsonData`（它内部才调真正的 `DeserializeFromJson`）。
- 搜不到 → 说明 NodeCanvas 被换回了原生版，那时才需要改用 B 版 `g.Deserialize(json, null, true)`，并重新验证一遍 §0.0 的 6 步。

> 也就是说：**同工程内所有人结论一致，不需要各自判断。** 这张表存在的意义只是——哪天有人升级了 NodeCanvas，能一眼看出该怎么改。

---

### 附录 A — 没有本仓库脚本时的兜底（纯标准库，可整段复制）

#### A.1 校验（等价于 `bt_json_tool.py verify`）

```python
import json, sys
d = json.load(open(sys.argv[1], encoding='utf-8'))
n, c = d['nodes'], d['connections']
S = lambda x: int(x['_sourceNodeID']) if '_sourceNodeID' in x else int(x['_sourceNode']['$ref'])
T = lambda x: int(x['_targetNodeID']) if '_targetNodeID' in x else int(x['_targetNode']['$ref'])
err = []
if [x.get('$id') for x in n] != [str(i) for i in range(len(n))]: err.append('$id 与下标不一致')
for k, x in enumerate(c):
    s, t = S(x), T(x)
    if not (0 <= s < len(n) and 0 <= t < len(n)): err.append('连线 #%d 越界' % k)
    if '_sourceNodeID' in x and int(x['_sourceNodeID']) != int(x['_sourceNode']['$ref']): err.append('src 不一致 #%d' % k)
    if '_targetNodeID' in x and int(x['_targetNodeID']) != int(x['_targetNode']['$ref']): err.append('tgt 不一致 #%d' % k)
ch = {}
for x in c: ch.setdefault(S(x), []).append(T(x))
seen, st = set(), [0]
while st:
    i = st.pop(); seen.add(i); st += ch.get(i, [])
lost = sorted(set(range(len(n))) - seen)
ps = [(x['_position']['x'], x['_position']['y']) for x in n]
if len(set(ps)) != len(ps): err.append('坐标重叠')
print('节点 %d 连线 %d' % (len(n), len(c)))
if lost: print('[warn] 不可达 %d 个：%s' % (len(lost), lost[:20]))
print('结论：' + ('通过' if not err else '不通过 -> ' + '; '.join(err[:5])))
sys.exit(0 if not err else 1)
```

#### A.2 大纲（等价于 `bt_outline.py`）

```python
import json, sys
d = json.load(open(sys.argv[1], encoding='utf-8'))
n, c = d['nodes'], d['connections']
S = lambda x: int(x['_sourceNodeID']) if '_sourceNodeID' in x else int(x['_sourceNode']['$ref'])
T = lambda x: int(x['_targetNodeID']) if '_targetNodeID' in x else int(x['_targetNode']['$ref'])
ch = {}
for x in c: ch.setdefault(S(x), []).append(T(x))
CMP = {0: '==', 1: '>', 2: '<', 3: '>=', 4: '<='}
def lab(x):
    t = x.get('$type', '?').split('.')[-1]
    k = x.get('_action') or x.get('_condition')
    if not k: return t + (' %.2fs' % x['timeout']['_value'] if 'timeout' in x else '')
    tt = k.get('$type', '').split('.')[-1]
    if tt == 'SetFloat': return '设置[%s = %s]' % ((k.get('valueA') or {}).get('_name', ''), (k.get('valueB') or {}).get('_value', 0))
    if tt == 'CheckFloat': return '判断[%s %s %s]' % ((k.get('valueA') or {}).get('_name', ''), CMP.get(k.get('checkType') or 0, '?'), (k.get('valueB') or {}).get('_value', 0))
    for key in ('AbilityAsset', 'BuffTid', 'TimerId', 'Rid', 'Dir'):
        if key in k: return '%s(%s %s=%s)' % (t, tt, key, k[key].get('_name') or k[key].get('_value'))
    return '%s(%s)' % (t, tt)
seen = set()
def rec(i, ind):
    seen.add(i); print('  ' * ind + '#%d %s' % (i, lab(n[i])))
    for j in ch.get(i, []): rec(j, ind + 1)
rec(0, 0)
lost = sorted(set(range(len(n))) - seen)
print('\n--- 节点 %d，根可达 %d ---' % (len(n), len(seen)))
if lost: print('提示：%d 个不可达，前 20 个：%s' % (len(lost), lost[:20]))
```


## 4. 技能与表现

### 4.1 新建一个技能 = 12 个文件成套建

以 21105「强击」为例（成套提交过，可当模板）：

| # | 文件 | 作用 |
|---|---|---|
| 1 | `client/dev/design/original_excel/法宝战斗/Global_法宝战斗_技能.xlsx` | **大表**（手填） |
| 2 | `client/dev/design/excel/法宝战斗/法宝战斗_技能/Global_技能主表_ResSpellNew.xlsx` | **小表**（导出产物） |
| 3 | `Assets/datas/gameplay_ability/GameplayAbilityLib/Spell/GA_<tid>.asset` | **GA** |
| 4 | `Assets/design/battle_assets/spell_flow/attack/skill_<tid>_flow.asset` | **流图** |
| 5 | `Assets/design/public_editor/time_action_line/skill_timeline/skill_<tid>_tl.playable` | **Timeline 源** |
| 6 | `Assets/design/public_assets/time_action/skill_<tid>_tl.asset` | **TimeAction 产物** |
| 7 | `Assets/design/public_editor/skill_editor_data/skill_data_<tid>.asset` | **技能编辑器数据** |

（3~7 各有 `.meta`。`skill_data` 关键字段：`gas_asset` / `timelineAsset1` / `flow_asset` / `skillId` / `SkillType` / `InputId` / `TargetType` / `TargetRelation`。）

### 4.2 GA 字段

```yaml
UniqueName: GA_S21105        # = 资产名，运行时按名查找
SpellTid: 21105              # 与大表对齐
timeline_asset_full_path / flow_asset_full_path
TargetType: 3                # none0 empty1 unit2 point3 col_unit4 transform6
TargetRelation: 2            # FRIENDLY1 HOSTILE2 NEUTRAL3
Priority / TargetSelectDistance / AttackDistance
```

| Tag 字段（都是 `GameplayTag[]`，不是容器） | 语义 |
|---|---|
| `AssetTags` | 描述性标签（伤害/治疗/控制…） |
| `CancelAbilityTags` / `BlockAbilityTags` | 激活时取消 / 阻塞带这些 tag 的技能 |
| `ActivationOwnedTags` | 激活期间持有者获得 |
| `ActivationRequiredTags` / `ActivationBlockedTags` | 必须全有 / 有任一就不能激活（**受控禁放配这里**） |
| `TargetFilterTags` | 目标必须携带（`TargetType==unit` 时基类复核） |

> 不要新建单个 `GameplayTag` 字段当配置项（没有 drawer，Inspector 退化成 `Hash_code`+`Name`）；`GameplayTagContainer` 没有 `[Serializable]`，资产里存不了。

### 4.3 GE / Buff 字段

```yaml
DurationPolicy: 3        # 1=Instant；3=Duration
Duration: 10             # ⚠️ 单位是【秒】；buff 表 buff_duration 是【毫秒】，两处要一起改
GrantedTags: [...]       # 持续期间授予的 tag
GrantedAbilities: [{AbilityAsset, ActivationPolicy: 2(on_spawn), DeactivationPolicy: 1, RemovePolicy: 1}]
RemoveGameplayEffectsWithTags: [...]   # Instant GE 专用：清掉带这些 tag 的 GE
BlockAbilityTags: [...]  # 激活期间 block 带这些 tag 的能力（禁技能用这个）
CueOnAdd / CueOnRemove / CueDurational / CueOnExecute
```

**链路规律**：buff 表的 `gameplay_effect_name` 是**按资产名字符串**绑定（不是 guid）→ `GE_xxx` → `GrantedAbilities` → `GA_xxx`。

### 4.4 Tag 三件套（改 tag 必须三处同步）

| 文件 | 内容 |
|---|---|
| `ProjectSettings/GameplayTagsAsset.asset` | 树本体：`_stable_id`(=hash) / `_name` / `_depth` / `_comment` |
| `.../GeneratedCode/TagLib.gen.cs` | 静态属性 + 名字→tag |
| `.../GeneratedCode/GameplayTagsManager.gen.cs` | 节点树 + 两个字典 |

`TagHash = FNV1a64(完整路径)`；`_depth` 与层级一致。最稳是在编辑器里用 Gameplay Tag 工具重生成。**这三个文件极易被别人同时 checkout**，改前 `p4 opened` 看一眼。

### 4.5 Timeline / TimeAction（**硬规则：`.playable` 与 `.asset` 必须成对**）

TimeAction 是「**Timeline 源 + 运行时产物**」双文件结构，缺一不可：

| 角色 | 路径 | 谁改 | 作用 |
|---|---|---|---|
| **源** | `Assets/design/public_editor/time_action_line/<分组>/<name>.playable` | Timeline 编辑器 / 人 | 可视化编辑动作、动画、特效、cue |
| **产物** | `Assets/design/public_assets/time_action/<name>.asset` | 由源导出 | 运行时按名字加载 |

- 两端**同名**，`.asset` 内部的 `_name` 也必须与之相同（`TimeActionGroup.C_FILE_PATH_FORMAT` 用 `_name` 拼路径）。
- **buff 类 cue 命名约定：`buff_<buffId>`**（`time_action_line/buff/` 下已有 `buff_1700011` 那一批）。
- **适用范围**：凡是要被 TimeAction 系统**按名字加载**的（技能 `skill_<tid>_tl`、buff cue `buff_<tid>`、各类 `*_cue`）**必须成对**。
  `time_action_line/` 下还有一批**纯表演 timeline**（NPC 演出等），它们不走 TimeAction 加载，不强制有 `.asset`。
- **只写 `.asset` = 违规**。后果不是"跑不了"，而是：
  - Timeline 窗口里搜不到、**别人无法可视化维护**；
  - 别人按流程从 playable 批量导出时，它是**没有源的孤儿**，改一次就丢；
  - 交付时程序无法核对视觉意图，只能看 YAML。
- **只写 `.playable` 也不够**：运行时不会去读 playable，必须有导出的 `.asset`（`_dura` / 动作列表都在产物里）。
- `_infinite: 1` + `_dura: Infinity` = 一直循环，靠外部停止（buff 移除 / 组结束）。项目里 `*_loop.playable` 导出的 `_dura` 就是 `Infinity`。
- `TimeAction_Anim` 的 `_normal` 是**动画名（string）**，运行时 `Animator.CrossFade(name)`；`.playable` 里的 `AnimAsset` 用 `_normal_clip` 引 `.anim` 的 guid。

**交付前自检（把孤儿全找出来）**

```python
# python tools/check_timeaction_pairs.py
import os, re, glob

ROOT = r"D:/WorkSpace/ProjectXYY/client/unity"
ASSETS = os.path.join(ROOT, "Assets/design/public_assets/time_action")
PLAYS = os.path.join(ROOT, "Assets/design/public_editor/time_action_line")

def stem(p):
    return os.path.splitext(os.path.basename(p))[0]

assets = {stem(p): p for p in glob.glob(ASSETS + "/*.asset")}
plays = {stem(p): p for p in glob.glob(PLAYS + "/**/*.playable", recursive=True)}

orphan_asset = sorted(set(assets) - set(plays))   # 有产物没源 → 违规
orphan_play = sorted(set(plays) - set(assets))    # 有源没产物 → 没导表

print("== 只有 .asset，没有 .playable（违规，必须补源）==")
for n in orphan_asset:
    print("  ", n, "->", assets[n])

print("== 只有 .playable，没有 .asset（未导出）==")
for n in orphan_play:
    print("  ", n, "->", plays[n])

# 顺手校验 _name 与文件名一致
bad = []
for n, p in assets.items():
    s = open(p, "rb").read().decode("utf-8", "ignore")
    m = re.search(r"_name: (\S+)", s)
    if m and m.group(1) != n:
        bad.append((n, m.group(1), p))
print("== _name 与文件名不一致（加载会失败）==")
for n, real, p in bad:
    print("  file=%s  _name=%s  %s" % (n, real, p))
```

> 手写 `.playable` 的最小结构见 §9.2；生成脚本见附录 A 的 `make_buff_cue_playables.py`。
> 脚本已落在 `.workbuddy/check_timeaction_pairs.py`，可直接 `python .workbuddy/check_timeaction_pairs.py`。

**项目现状（2026-11-23 实测）**：`public_assets/time_action` 与 `time_action_line` 对照后，有 **9 个只有 `.asset` 的老孤儿**：

```
bullet_40026_tl   bullet_52209_tl   bullet_70187_tl   dazuo_zuoxia_loop   npc_talk
player_ride_bird  player_ride_bird_dismount  skill_25020_tl  skill_70104_tl
```

另有 113 个 `.playable` 没有同名 `.asset` —— 多数是 NPC 表演 timeline（不走 TimeAction），少数可能是命名不一致。
**这 9 个是历史遗留，不是范例**：新建/改动的 TimeAction 一律成对，别再往里加。


**QTE 口径（Ryan）**：「不要改 QTE」= 不动 QTE 框架/逻辑（`QTESystem`/`QTEInstance`/presenter/`QTEPanel`）；但**某玩法不再走 QTE 后，该删的 `TimeAction_QTEStart` / `QTEConfig_OnceClick` 就要删掉**。判据：改的是「谁在用 QTE」（可以改）还是「QTE 自己怎么工作」（不动）。

### 4.6 流图 YAML 手术

`Assets/design/battle_assets/spell_flow/attack/skill_<tid>_flow.asset`：`_nodes` + `_connections` + `references.RefIds`（按 `rid` 索引）。

常用节点：`FlowSpellHitEvent` / `SetVariableULong` / `Split` / `FlowApplyGASEffectToUnit` / `FlowRemoveLooseGameplayTag`（清不掉 GE 授予的 tag）/ `FlowPlayTimeActionAndWaitForEvent`。

**纪律**：先备份 → 按 `rid` 定位块 → 插完节点**重新定位 `_connections:`** 再插连线（否则连线插进 `_nodes` 里）→ 验证节点/连线数（正常 +1/+1）。

### 4.7 让 buff 播动画（本次 100155/100156 的完整配方）

```
buff 表行（gameplay_effect_name）
  → GE（DurationPolicy 3、Duration 秒、CueDurational 指向 GC）
    → GC（GameplayCueTimeActionDurational，TimeAction = buff_<tid>）
      → TimeAction 资产（_dura Infinity + TimeAction_Anim 若干）
        → 动画 clip
```

- **必须用 `GameplayCueTimeActionDurational`**：`OnAdd` 起播、`OnRemove` 里 `StopTimeAction` + 可 `ResetAnimatorOnRemove` 回待机。
  **`GameplayCueTimeActionOneShot`（碎裂用的那个）只管起播不管停**，配无限循环会残留姿势。
- 「起手 + 无限循环」写成**一个** TimeAction：两个 `TimeAction_Anim`，前段 `_infinite: 0`，后段 `_infinite: 1`。
- ⚠️ **`TimeAction_Anim` 播不出动画是静默的**：动画名在该模型不存在 / Rig 不匹配时 `CrossFade` 返回 false，Handler 不检查返回值、不打日志。唯一线索是 `[Framework]TimeActionHandler_Anim动画X没有设置循环...` 这类 warn，或者 Animancer 的 `do not match the Rig`。
- ⚠️ **`ani_comm_*` 不是「全角色通用」**：`ani_comm_hurt_knock_back_loop` 全项目只有 `pc0201` 一份；126 个 monster 模型里连 `ani_comm_hurt` 也只有 5 个有。给某个模型配动画前先 `find formal/actor/animation -name "<动画>.anim"` 看覆盖。
- ⚠️ **Rig 不匹配**：主角组合模型 `cb_pc_m0010` 用 `pre_avatar_08_cs_player` 骨架，播 pc0201 的 clip 会报 `744 of 2561 bindings do not exist in the Rig` → 动画残缺/看起来没播。

**「不可操控」的正确配法（实测代码链路）**

| 效果 | 做法 | 依据 |
|---|---|---|
| 禁移动 | `GrantedTags` 加 `Restriction.Input.DisableMove` | `MoveInputComponent` 注册了该 tag 事件，是真正停住玩家的入口 |
| 禁技能 | GE 的 `BlockAbilityTags: [Asset.Spell]` | `GameplayEffectSpec` 激活期间 `BlockAbilitiesWithTags` |
| 状态标记 | `GrantedTags` 加 `State.Buff.Stunned` | 语义标签 / 别处判定 |

⚠️ **只加 `State.Buff.Stunned` 禁不了操作**：340 个技能 GA 里只有 2 个把它写进 `ActivationBlockedTags`，`MoveInputComponent` 也不看它。
⚠️ `BuffDisableMoveAbilityAsset` / `BuffDisableSpellAbilityAsset` 的 `Apply()` 是**空实现**，挂上等于没挂。

### 4.8 「周围有某状态才能放」——走程序的门闩

权威文档：`Assets/Packages/GameSystems/Summer.Battle.Spell/Doc/近距目标门闩与情境技能_使用说明.md`

三层：① 敌人侧 buff/GE 挂业务状态 tag → ② 主角侧 `ProximityTargetGateComponent` 按 `ProximityTargetGateConfig.asset` 规则扫描、给 ASC 加门闩 LooseTag → ③ `ProximityGatedSpellAbilityAsset` 的 `ActivationRequiredTags` 填门闩 tag，UI 由规则上的 `ShowContextualPrompt` 决定弹 F 键面板还是只切槽位。

**不要再自己写 GameplaySystem + 每帧扫描 + 手动实例化按钮 prefab**（21105 的原型做法，已被 `237374` 的正式实现替代）。

### 4.9 投技（Grab）

`TimeActionHandler_Grab`（`Common/TimeActionHandler_Grab.cs`）：

- Clip 是 `GrabAsset`（`_conf._target_buff_tid` 必填）。
- `OnBegin` 会**自己 `AddBuff(target, _target_buff_tid, casterRid, 0f)`**；`OnEnd → _cleanup() → _remove_buffs()` 移除。
- ⚠️ **不要再用 Buff 轨/别的途径加同一个 buff**：同 tid 已存在时 `BuffAttachDecisionPlanner` 返回 `Ignore` → `AddBuff` 返回 0 → `_fail("被抓方 Buff 添加失败")` → **投技整个不成立**。
- `Tick` 每帧 `_is_intact()` 检查 buff 是否 Active，断了就“投技提前结束”并 Cancel 技能。
- 缓冲窗口 = clip 时长；投技结束 buff 就被摘，动画随之停。

---

## 5. 改表

### 5.1 大表 / 小表

- **大表** = `original_excel/<分组>/*.xlsx`（手填）；**小表** = `excel/<分组>/<子目录>/*.xlsx`（一张 sheet 一张小表）。
- **大表 + 小表整组 checkout**，同一 CL，避免别人 sync 后不一致。
- 只在「小表导出结果会不一致」时才重新导表。
- **禁止用 openpyxl 保存**项目 xlsx（会写坏 `externalLinks`、丢 `calcChain`/`printerSettings`）→ 用 **zip/XML 手术**：只改目标 sheet 的 XML（追加 `<row>`、更新 `<dimension>`、补 sharedStrings），其余部件原样写回。

### 5.2 加一行 buff 的两个必踩坑

1. **克隆模板行时，带 `<f>` 的单元格必须降级成静态值。**
   大表 `W` 列是共享公式 `<f t="shared" ref="W10:W41" si="0">`，整行克隆会让同一个 `si` 锚点出现两次 → **Excel 判定损坏、弹修复**（表现：自动化 `Workbooks.Open` 报「不能取得类 Workbooks 的 Open 属性」）。
   做法：字符串取缓存 `<v>` 写回 sharedStrings、数值直接写 `<v>`，去掉 `t="str"`。
2. **`sharedStrings` 的 `count` = 全工作簿 `<c t="s">` 引用总数**，不是新增字符串数。克隆 2 行会新增 26 个引用，只 +4 就对不上。重算方式：遍历所有 `xl/worksheets/sheetN.xml` 统计。

**唯一可靠的校验**：把文件复制一份，用 Excel COM 打开副本（`$xl.Workbooks.Open($p,0,$true)`），能开 = 没坏；同时读回第 N 行确认值。openpyxl 能读不能证明 Excel 能开。

### 5.3 别人先提交了（P4V 显示 `#34/35` 黄叹号）

1. `filelog -m 4` + `have` 确认本地基版本与 depot 版本；`p4 print -q > tmp.xlsx` 先**只读**检查目标 id 是否被占。
2. 备份本地改动 → `p4 revert` → `p4 sync`。
3. ⚠️ **Excel 开着时 `revert/sync` 会静默失败**（`can't update modified file`，revert 还照报 reverted）→ 先关 Excel（`~$xxx.xlsx` 锁文件存在即未关）。
4. 在最新基版本上重放行 → `p4 edit` → `BinCmd.exe` 导表 → 校验 `data.bytes` / `merge_xml` → Excel 实测打开。
5. **buff id 若被迫改号**，要连带改：表两行 `buff_id`/`buff_group_id`、TimeAction `.asset` 文件名 + `_name`、`.playable` 文件名 + `m_Name`、GC 的 `TimeAction` 字符串。（`GE_/GC_` 名字里没有 id，不用动。）

### 5.4 导表

```bash
client/dev/design/tools/Output_BinTools/win-x64/BinCmd.exe     # 无参 = client 全流程
```

- 读 `excel/`（**小表**），写 `Assets/design/public_output/bin_data/data.bytes` + `output/public_output/merge_xml/`。
- 成功标志：`Config/Rule/Numerical/Data/Check Error` 全 0。
- 校验：`grep -ac "<GE 名>" data.bytes`（二进制里字符串仍可搜到）+ `merge_xml/resbuff_all.xml` 里能找到新 id。
- ⚠️ **`data.bytes` 是共享生成物**（jenkins_pc 和多人都开着）→ **不要收进自己的 CL**，提交后由 CI 重导。

---

## 6. 策划使用规范

### 6.1 所有改动 checkout 到自己的新 CL

```bash
p4 change -i < spec          # 描述用真 tab
p4 edit / p4 add <files>     # 新增连 .meta 一起 add
p4 opened -c <CL>            # 复查
p4 status <相关目录>          # 必须干净
```

一条需求一个 CL；`p4 edit` 提示 `also opened by` → 先沟通。

### 6.2 不允许上传

**Agent 一律不执行 `p4 submit`。** 提交权属于自然人：Agent 把改动做成 pending CL（或按需 shelve）后交给人，
由人的判断决定是否 submit、何时 submit。Agent 也不得用 `p4 submit -c`、`p4 shelve` 以外的任何方式绕过。

### 6.3 不允许改代码（`.cs`）—— 唯一例外

默认不碰。若本地验证必须改：

1. 文件头加注释：
   ```csharp
   // ============================================================
   // 【策划临时改动 · 禁止上传 · 仅用于本地验证】
   // 正式实现请由程序用项目内既有框架重写；本文件不得 submit。
   // 负责人：<策划名>  日期：<yyyy-MM-dd>  关联需求：<STORY ID>
   // ============================================================
   ```
2. CL 描述里单独列一条「以下 .cs 为策划本地验证用，禁止提交」。
3. **交付 / shelve 前把这些 `.cs` 从 CL 剔除**，并在交接说明里列出「需程序正式实现的能力点」。

一句话：**资产能表达的绝不改代码；代码才能表达的，改了也要标记清楚、交付前撤掉。**

### 6.4 不留半成品现场

临时日志、临时脚本放工作区外或 `.workbuddy/`（不入库、不被 Unity 导入）；不要把 `Assets/.../json/*.json` 当输入源。

### 6.5 交付前检查清单（逐条打勾）

```text
[ ] 每个 TimeAction 都是 .playable + .asset 成对，且 _name == 文件名      ← 跑 §4.5 自检脚本
[ ] 新增/改动的文件全部 p4 opened（含 .meta），p4 status 相关目录干净
[ ] .cs 零改动；若必须改，已加「禁止上传·仅本地验证」头注释并计划 revert
[ ] 表：大表 + 小表同 CL；克隆行已做公式降级；sharedStrings count 已重算
[ ] 表：导表 0 Error；data.bytes 能搜到新 GE 名；merge_xml 有新 id
[ ] 两张表都能被 Excel 打开（无「修复」提示）
[ ] 资产改名/改引用后，Unity 已重新导入（否则运行期静默失败）
[ ] 逻辑链路改动已拉只读 subagent 审计，拿到「文件:行号」证据
[ ] 交付说明写清：改了哪些文件 / 实质 diff / 验证证据 / 需程序正式实现的点
```

---

## 7. 已跑通的完整案例

### 7.1 强击 21105（原型 → 程序正式实现）

需求：平时不可释放；周围有「护身碎裂」目标时可放；自动选最近；覆盖式 F 键提示；释放后清目标碎裂；常态装配。

原型链路：碎裂 buff 100153 的 `GrantedTags`（Stunned + `Guard.Broken`）当窗口 → 目标侧上报候选 → 玩家侧复核（敌对/存活/距离/无遮挡/带 Broken/取最近）→ F 键 → `ASC.TryActivateAbility(GA_S21105)` → 流图命中分支 `FlowApplyGASEffectToUnit(GE_QiangjiClearCrack)` → 瞬时 GE 用 `RemoveGameplayEffectsWithTags` 清碎裂。

三条可复用结论：
1. 检测放在**有状态的那一方**（目标自己上报），玩家侧只复核。
2. UI prefab 必须是配置项（SO 上的 `GameObject`），代码里不出现资源路径。
3. 不要复用 QTE 的 Panel/Presenter（`UIQTEOnceWidgetPresenter` 按键成功后无条件 `Close()` 自己）；裸 instantiate 时 `_atlas_panel_id==0`，非 Common 图集 `_load_sprite` 返回 null → 图标做进 prefab。

**现状**：`237089` 已提交 12 文件；原型已 revert 下线；正式实现是 `237374`（门闩 + 情境技能面板），我们的 `GE_QiangjiClearCrack.asset` 被收走继续用。上面 4 个资产 depot 已到 `#2`，再动要先 `p4 sync`。

### 7.2 buff 播循环动画（100155 / 100156）

| buff | 内容 |
|---|---|
| 100155「天落地重击·循环表现」 | TimeAction `buff_100155`：`ani_comm_skyground_heavy_1_start`（0~1s）→ `_loop`（1s 起 infinite）；GE 带 Stunned + DisableMove + BlockAbilityTags(Asset.Spell) |
| 100156「击退·循环僵直」 | TimeAction `buff_100156`：`ani_comm_hurt_knock_back_loop`（0~0.033，infinite）；同样不可操控 |

---

## 8. 踩坑清单

### 8.1 Unity / 编辑器

| 坑 | 现象 | 解法 |
|---|---|---|
| Unity 不主动刷新 | 改了 `.cs`/资产没反应 | `tz-unity` MCP 在线时必须由 Agent 调 `refresh_unity` → `editor_state` → `read_console`；仅 MCP 离线时请人切回 Unity 窗口 |
| 只看 Console 会漏 | 编译错误被淹 | 读 `Editor.log` 搜 `error CS` |
| Info 日志带调用栈 | 以为报错 | 本项目 `UnitySink` 对 Info 也打栈，正常 |
| ScriptableObject 类名=文件名 | `missing the class attribute 'ExtensionOfNativeClass'` | 文件必须与类同名（改名保留原 `.meta` guid） |

### 8.2 序列化 / YAML

| 坑 | 现象 | 解法 |
|---|---|---|
| 脚本写 YAML 变 LF | `p4 diff` 整文件重写 | 写完恢复 CRLF |
| **MSYS 把 `\n`/`\t` 改成 `/n` `/t`** | 正则/字符串莫名不匹配、文件里出现 `/n` | 用 `chr(10)`/`chr(9)`，**或把脚本写成 `.py` 文件再执行**（heredoc 里最容易被改） |
| 单个 `GameplayTag` 字段 | Inspector 显示 `Hash_code`+`Name` | 改 `GameplayTag[]` |
| `GameplayTagContainer` 存不进资产 | 加字段没反应 | 没有 `[Serializable]` |
| 手改流图用行号偏移 | 第二次替换把连线写坏 | 每次按 `rid` 重新定位 |

### 8.3 行为树

| 坑 | 现象 | 解法 |
|---|---|---|
| 缺外层 `$type` | 抽象类实例化异常 + 全树静默失败 | 两层 `$type` 都给 |
| 用 `Deserialize` 判成功 | 报成功但树没变 | 只能 `SaveSerializedJsonData` |
| `canvasGroups.rect` 格式 | 注释框只剩名字 | JSON 用 `{xMin,yMin,xMax,yMax}` |
| `CondBuffStackCompare` | 恒 false | 「buff 不存在」返回 `skip_buff_not_found`，`IsSuccess=false` |
| `ActionNode` 是叶子 | 挂子节点非法 | `maxOutConnections=0` |
| `RemoveBuff → EndAbility` | 正在播的 timeline 被掐 | 链路会走 `_stop_all_timeline()` |

### 8.4 动画 / 表现

| 坑 | 现象 | 解法 |
|---|---|---|
| 动画名在该模型不存在 | 静默不播、无日志 | 先 `find` 确认该模型有 `.anim` |
| Rig 不匹配 | `do not match the Rig`，缺几百个 binding | 换该骨架的动画 |
| `_infinite` 但 clip 没勾 Loop Time | warn「会导致动画停在最后一帧」 | 确认 clip 的 `m_LoopTime`（`*_loop.anim` 一般应为 1） |
| cue 改名后没重导入 | 时间轴完全不播且无报错 | 让 Unity 重新导入；`TimeActionGroup.TryLoad` 失败只打 Debug |
| `TimeAction_Buff` 的 host | buff 加给了谁取决于 `_host`（0=主体/3=当前目标） | 先看清 host 再配 |

### 8.5 表

| 坑 | 现象 | 解法 |
|---|---|---|
| 克隆行带共享公式 | Excel 弹修复 / COM 打不开 | 公式单元格降级为静态值（§5.2） |
| `sharedStrings.count` 算错 | 同上 | 按全工作簿 `t="s"` 引用数重算 |
| Excel 开着改表 | `revert/sync/写文件` 静默失败 | 先关 Excel（看 `~$` 锁文件） |
| openpyxl 保存 | 外部链接/calcChain 损坏 | zip/XML 手术 |

### 8.6 逻辑改动必须做只读审计（Ryan 硬要求）

**导入成功 ≠ 逻辑生效。** 改完行为树 / buff-GE-GA 链路 / timeline / 配表影响面后：

- 拉 subagent 做**只读**代码链路模拟（禁止 Write/Edit、禁止 p4 写命令、禁止跑导表）；
- 要求逐环读源码，给「文件:行号 + 关键代码」证据，输出「通过/不通过/存疑 + 必须修的问题」；
- 修完**再拉一轮终验**，直到判定可交付；新发现回写本文。

这类审计才抓得到的问题：节点语义与直觉相反（恒 false 卡死状态机）、表现被掐（`EndAbility → _stop_all_timeline()` 把 2.67s 掐成 0.3s）、数据残留（`RemoveGameplayEffect` 绕过 `BuffService`）、软锁（只等外部信号无兜底）。

---

## 9. 附：两个「手搓资产」的结构参考

### 9.1 手工生成 TimeAction `.asset`（无 playable 时的最小结构）

```yaml
MonoBehaviour:
  m_Script: {fileID: 11500000, guid: c5b46cd7cf9540f69ff2e95aa95dc64a, type: 3}  # TimeActionGroup
  m_Name: buff_100156
  _name: buff_100156        # 必须与文件名一致（运行时按它拼路径）
  _dura: Infinity
  _actions:
  - rid: <int64>
  _sections: []
  references:
    version: 2
    RefIds:
    - rid: <int64>
      type: {class: TimeAction_Anim, ns: Summer, asm: Summer.TimeActionExtensions}
      data: { _start: 0, _end: 0.033333335, _infinite: 1, _normal: <动画名>, _apply_motion: 0, ... }
```

字段模板最省事的做法：从一个已验证的同类型 `.asset` **整块复制 TimeAction_Anim 的 data 段**，只改 `_start/_end/_infinite/_normal/_apply_motion`。

### 9.2 手工生成 `.playable`（Timeline）

以 `time_action_line/fabao_hs/fabao_guard_crack_cue.playable` 为模板，最小对象集：

```
&11400000             PlayableAsset（script bfda56da…），m_Tracks: [{fileID: <-100>}]，m_FixedDuration/m_EditorSettings/m_DurationMode
&-100                 GroupTrack（script d0fc6f51…），m_Parent: {fileID: 11400000}，m_Children: [{fileID: <-200>}]
&-200                 AnimTrack（script 8f34f6e6…），m_Parent: {fileID: -100}，m_Clips: [...]
&-30x                 AnimAsset（script d8b44b08…），_normal_clip: {fileID: 7400000, guid: <anim guid>, type: 2}，_infinite，_apply_motion._value
```

要点：
- 文件必须 **CRLF**；`m_Name` 用 `"\uXXXX"` 转义或纯 ASCII；
- 每个 clip 的 `m_Asset` / `m_ParentTrack` 必须指向存在且正确的 fileID（生成后自查「悬空引用」）；
- clip 的 `m_Start` / `m_Duration` 决定导出后的 `_start` / `_end`；`AnimAsset._infinite` 决定循环；`_apply_motion._value` 决定是否带位移；
- 生成脚本参考 `.workbuddy/make_buff_cue_playables.py`（**用文件跑，不要 heredoc**）。

---

## 10. 工作区易失性（血的教训）

工作区根目录的 `*.md`、`.workbuddy/*.py` **不入库**，2026-11-21→23 之间被整体清掉过一次（含本文原版和项目 memory 日志）。

**因此**：
- 生成的重要文档/脚本，除工作区外，**在 `C:\Users\<user>\.workbuddy\skills\projectxyy-designer\references\` 下留一份副本**（那里不受工作区清理影响）。
- 项目 memory 日志同理，别只写 `.workbuddy/memory/`。

---

*2026-11-23 重建。新增坑或新通道请直接补进来，别另开文档。*


---


---


## 附录 A. 脚本源码全文（可直接复制使用）


以下脚本都是**实测跑通**的，依赖标准库，路径按项目常量改即可。

### bt_json_tool.py（行为树 JSON 校验 / 布局 / 大纲）

路径：`C:\Users\Ryan_Remote\.workbuddy\skills\unity-nodecanvas-bt\scripts\bt_json_tool.py`

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NodeCanvas 行为树 JSON 的离线校验 / 排版工具（C2 JSON 通道配套）。

    python bt_json_tool.py verify  <x.json>
    python bt_json_tool.py layout  <x.json> --check     # 只比对，不写盘
    python bt_json_tool.py layout  <x.json> --apply     # 按算法重排并写回
    python bt_json_tool.py outline <x.json>             # 缩进大纲

纯标准库，不需要 Unity / pyyaml。用法与判据见 references/bt_sop.md §4–§6。
"""

import io
import json
import sys

X0, X_STEP, Y0, Y_STEP = 160.0, 180.0, 100.0, 105.0
PARENT_BIAS = 0.4


# ---------------------------------------------------------------- 解析
def load(path):
    raw = io.open(path, "rb").read()
    return json.loads(raw.decode("utf-8")), raw


def src(c):
    return int(c["_sourceNodeID"]) if "_sourceNodeID" in c else int(c["_sourceNode"]["$ref"])


def dst(c):
    return int(c["_targetNodeID"]) if "_targetNodeID" in c else int(c["_targetNode"]["$ref"])


def children(conns):
    ch = {}
    for c in conns:
        ch.setdefault(src(c), []).append(dst(c))
    return ch


# ---------------------------------------------------------------- verify
def cmd_verify(path):
    d, raw = load(path)
    nodes, conns = d["nodes"], d["connections"]
    errs, warns = [], []
    n = len(nodes)

    print("文件 %s  (%.1f KB, CRLF=%s)"
          % (path, len(raw) / 1024.0, b"\r\n" in raw))
    print("节点 %d，连线 %d" % (n, len(conns)))

    ids = [x.get("$id") for x in nodes]
    if ids != [str(i) for i in range(n)]:
        errs.append("$id 与下标不一致")

    bad = []
    for k, c in enumerate(conns):
        s, t = src(c), dst(c)
        if not (0 <= s < n and 0 <= t < n):
            bad.append((k, "out_of_range", s, t))
        if "_sourceNodeID" in c and int(c["_sourceNodeID"]) != int(c["_sourceNode"]["$ref"]):
            bad.append((k, "src_mismatch"))
        if "_targetNodeID" in c and int(c["_targetNodeID"]) != int(c["_targetNode"]["$ref"]):
            bad.append((k, "tgt_mismatch"))
    if bad:
        errs.append("连线异常 %d 条：%s" % (len(bad), bad[:5]))

    ch = children(conns)
    seen, stack = [], [0]
    while stack:
        i = stack.pop()
        seen.append(i)
        stack.extend(ch.get(i, []))
    seen_set = set(seen)
    if len(seen_set) != n:
        lost = sorted(set(range(n)) - seen_set)
        warns.append("从根不可达 %d 个节点（孤岛），下标：%s" % (len(lost), lost[:20]))

    dup = set()
    seen_edge = set()
    for c in conns:
        e = (src(c), dst(c))
        if e in seen_edge:
            dup.add(e)
        seen_edge.add(e)
    if dup:
        errs.append("重复边：%s" % list(dup)[:5])

    ps = [(x["_position"]["x"], x["_position"]["y"]) for x in nodes]
    if len(set(ps)) != n:
        errs.append("坐标重叠 %d 处" % (n - len(set(ps))))

    uids = [x.get("_UID", "") for x in nodes]
    nu = [u for u in uids if u]
    if len(set(nu)) != len(nu):
        errs.append("_UID 重复")
    if len(nu) != n:
        warns.append("%d 个节点 _UID 为空（老树允许，新节点必须给）" % (n - len(nu)))

    for w in warns:
        print("  [warn] " + w)
    for e in errs:
        print("  [ERROR] " + e)
    print("结论：" + ("通过" if not errs else "不通过（%d 条 error）" % len(errs)))
    return 0 if not errs else 1


# ---------------------------------------------------------------- layout
def compute_layout(nodes, ch):
    pos, cur = {}, [0]

    def rec(i, depth):
        kids = ch.get(i) or []
        if not kids:
            x = X0 + cur[0] * X_STEP
            cur[0] += 1
        else:
            xs = [rec(k, depth + 1) for k in kids]
            x = min(xs) + PARENT_BIAS * (max(xs) - min(xs))
        pos[i] = {"x": round(x, 1), "y": Y0 + depth * Y_STEP}
        return x

    rec(0, 0)
    return pos, cur[0]


def cmd_layout(path, write):
    d, raw = load(path)
    nodes, conns = d["nodes"], d["connections"]
    ch = children(conns)
    pos, leaves = compute_layout(nodes, ch)

    dev = []
    for i, p in pos.items():
        a = nodes[i]["_position"]
        if abs(a["x"] - p["x"]) > 1.5 or abs(a["y"] - p["y"]) > 1.5:
            dev.append((i, a["x"], a["y"], p["x"], p["y"]))

    xs = [p["x"] for p in pos.values()]
    ys = [p["y"] for p in pos.values()]
    print("叶子 %d，bbox %.0f x %.0f" % (leaves, max(xs) - min(xs), max(ys) - min(ys)))
    if not dev:
        print("现有坐标与算法完全一致（0 偏差）—— 可以放心用它排新图")
    else:
        print("与现有坐标不符 %d / %d 个节点（最大偏差 %.1f, %.1f）"
              % (len(dev), len(nodes),
                 max(abs(x[1] - x[3]) for x in dev), max(abs(x[2] - x[4]) for x in dev)))
        for x in dev[:8]:
            print("  #%-3d 现有(%.0f,%.0f) 算法(%.0f,%.0f)" % x)

    if not write:
        print("（--check 模式，未写盘）")
        return 0

    for i, p in pos.items():
        nodes[i]["_position"] = p
    crlf = b"\r\n" in raw
    txt = json.dumps(d, ensure_ascii=False, indent=4)
    txt = txt.replace("\n", "\r\n") if crlf else txt
    io.open(path, "w", encoding="utf-8", newline="").write(txt + ("\r\n" if crlf else "\n"))
    print("已按算法重排并写回 %s" % path)
    return 0


# ---------------------------------------------------------------- outline
CMP = {0: "==", 1: ">", 2: "<", 3: ">=", 4: "<="}


def label(x):
    t = x.get("$type", "?").split(".")[-1]
    task = x.get("_action") or x.get("_condition")
    if not task:
        extra = ""
        if "timeout" in x:
            extra = " %.2fs" % x["timeout"].get("_value", 0)
        if "maxCount" in x:
            extra = " 限次%s" % x["maxCount"].get("_value", "?")
        return t + extra

    tt = task.get("$type", "").split(".")[-1]
    if tt == "SetFloat":
        a = (task.get("valueA") or {}).get("_name", "")
        b = (task.get("valueB") or {}).get("_value", 0)
        return "设置[%s = %s]" % (a, b)
    if tt == "CheckFloat":
        a = (task.get("valueA") or {}).get("_name", "")
        b = (task.get("valueB") or {}).get("_value", 0)
        return "判断[%s %s %s]" % (a, CMP.get(task.get("checkType") or 0, "?"), b)
    if tt == "Wait":
        return "等待 %.2fs" % (task.get("waitTime") or {}).get("_value", 0)
    extra = ""
    for k in ("AbilityAsset", "BuffTid", "TimerId", "Rid", "Dir"):
        if k in task:
            v = task[k]
            extra = " %s=%s" % (k, v.get("_name") or v.get("_value"))
            break
    return "%s(%s%s)" % (t, tt, extra)


def cmd_outline(path):
    d, _ = load(path)
    nodes, conns = d["nodes"], d["connections"]
    ch = children(conns)
    seen = set()

    def rec(i, ind):
        seen.add(i)
        print("  " * ind + "#%d %s" % (i, label(nodes[i])))
        for k in ch.get(i, []):
            rec(k, ind + 1)

    rec(0, 0)
    lost = sorted(set(range(len(nodes))) - seen)
    print("\n--- 节点 %d，根可达 %d ---" % (len(nodes), len(seen)))
    if lost:
        print("提示：%d 个节点不可达（孤岛/旧版本残留），前 20 个：%s" % (len(lost), lost[:20]))
    return 0


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    cmd, path = sys.argv[1], sys.argv[2]
    flags = set(sys.argv[3:])
    if cmd == "verify":
        return cmd_verify(path)
    if cmd == "layout":
        return cmd_layout(path, "--apply" in flags)
    if cmd == "outline":
        return cmd_outline(path)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
```

### bt_outline.py（离线读 .asset 出大纲）

路径：`C:\Users\Ryan_Remote\.workbuddy\skills\unity-nodecanvas-bt\scripts\bt_outline.py`

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线解析 NodeCanvas BehaviourTree .asset，打印带参数的可读大纲。

不依赖 Unity、不依赖 MCP，也不需要 pyyaml —— 直接正则解析 Unity 序列化 YAML。

用法:
    python bt_outline.py <path-to-bt.asset>
    python bt_outline.py <path-to-bt.asset> --json      # 输出机器可读 JSON

原理:
    _graphSource._nodes 里的 rid 列表顺序 = 节点 id（0,1,2...）；
    _graphSource._connections 里的 rid 列表 = 连线；
    references.RefIds 里按 rid 存节点/任务/连线的 data。
"""

import argparse
import codecs
import io
import json
import os
import re
import sys

POS_RE = re.compile(r"_position: \{x: ([-0-9.]+), y: ([-0-9.]+)\}")
RID_LINE_RE = re.compile(r"^    - rid: (\d+)$")

COMPARE_METHOD = {0: "==", 1: ">", 2: "<", 3: ">=", 4: "<="}
E_COMPARE_TYPE = {0: "等于", 1: "不等于", 2: "大于", 3: "大于等于", 4: "小于", 5: "小于等于"}
TIMER_STATE = {1: "运行", 2: "暂停", 3: "停止"}


def _decode(text):
    text = str(text).strip().strip('"')
    try:
        return codecs.decode(text, "unicode_escape")
    except Exception:
        return text


def _split_blocks(lines):
    """把 references.RefIds 区段拆成 rid -> 文本块。"""
    blocks = {}
    order = []
    cur = None
    buf = []
    for line in lines:
        m = RID_LINE_RE.match(line)
        if m:
            if cur is not None:
                blocks[cur] = "\n".join(buf)
            cur = m.group(1)
            order.append(cur)
            buf = []
        elif cur is not None and line.startswith("      "):
            buf.append(line)
    if cur is not None:
        blocks[cur] = "\n".join(buf)
    return blocks, order


def _class_of(block):
    m = re.search(r"class: (.+?),", block)
    return m.group(1).strip() if m else "?"


def _parse_fields(block):
    """把 data 段解析成 {key: 标量 或 {name, value}}。"""
    out = {}
    key = None
    for raw in block.split("\n"):
        line = raw.strip()
        if key is not None and line.startswith("_name:"):
            out[key]["name"] = line.split(":", 1)[1].strip()
            continue
        if key is not None and line.startswith("_value:"):
            out[key]["value"] = line.split(":", 1)[1].strip()
            continue
        if key is not None and line.startswith("_targetVariableID"):
            continue
        m = re.match(r"^(\w+):$", line)
        if m:
            key = m.group(1)
            out[key] = {}
            continue
        m = re.match(r"^(\w+): (.+)$", line)
        if m:
            if m.group(1) != "type":      # 跳过 Unity 的 type 行
                out[m.group(1)] = m.group(2).strip()
            key = None
    return out


def _val(fields, key):
    v = fields.get(key)
    if isinstance(v, dict):
        name = _decode(v.get("name", ""))
        value = v.get("value", "")
        if name:
            return name if value in ("", "0", "{x: 0, y: 0, z: 0}") else "%s=%s" % (name, value)
        return value
    return "" if v is None else str(v)


def _label(task_cls, p, node_cls=None):
    """把任务类型 + 参数翻成人话。未知类型原样输出。"""
    if task_cls == "AiStartTimer":
        return "启动定时器[%s 时长=%s 状态=%s]" % (
            _val(p, "TimerId"), _val(p, "Duration"), TIMER_STATE.get(_int(p.get("State")), p.get("State")))
    if task_cls == "AiRestartTimer":
        return "重启定时器[%s]" % _val(p, "TimerId")
    if task_cls == "CondTimerState":
        state = TIMER_STATE.get(_int(p.get("State")), p.get("State"))
        inv = "非" if str(p.get("_invert")) in ("1", "true") else ""
        return "定时器[%s] %s%s" % (_val(p, "TimerId"), inv, state)
    if task_cls == "AiCastGASAbility":
        return "释放技能[%s]" % _val(p, "AbilityAsset").split("={")[0]
    if task_cls == "AiHasBuffByTid":
        return "自身有Buff[%s]" % _val(p, "BuffTid")
    if task_cls == "AiAddBuffByTid":
        return "加Buff[%s]" % _val(p, "BuffTid")
    if task_cls == "AiRemoveBuffByTid":
        return "移除Buff[%s]" % _val(p, "BuffTid")
    if task_cls == "AiGasHasTag":
        return "自身含Tag[%s]" % _val(p, "CheckTag")
    if task_cls == "CondGasAttribute":
        return "属性 %s %s%%" % (
            E_COMPARE_TYPE.get(_int(p.get("CompareType")), p.get("CompareType")), _val(p, "ThresholdPercent"))
    if task_cls in ("AiMonsterStandoffMove",):
        return "对峙移动[半径%s 内%s]" % (_val(p, "Radius"), _val(p, "RadiusInner"))
    if task_cls in ("AiMoveFollowUnit",):
        return "跟随目标[最近%s米]" % _val(p, "MinDistance")
    if task_cls in ("AiRndDirectionLR", "AiRndDirectionType2D"):
        return "随机方向"
    if task_cls == "AiPlayVoiceByName":
        return "语音[%s]" % _val(p, "SoundName")
    if task_cls == "AiRaiseBattlePerformanceLevelEvent":
        return "战斗表演事件[%s]" % _val(p, "EventID")
    if task_cls in ("AiGetDisBetweenUnit", "AiGetDisBetweenUnitAndUnit"):
        return "记录单位间距离"
    if task_cls == "AiGetTargetPos":
        return "取目标位置"
    if task_cls == "AiSetUnitFaceToUnit":
        return "面朝目标"
    if task_cls == "CheckFloat":
        return "判断[%s %s %s]" % (
            _val(p, "valueA"), COMPARE_METHOD.get(_int(p.get("checkType")), "?"), _val(p, "valueB"))
    if task_cls == "CheckBoolean":
        return "判断[%s == %s]" % (_val(p, "valueA"), _val(p, "valueB"))
    if task_cls == "SetBoolean":
        return "设置[%s = %s]" % (_val(p, "boolVariable"), p.get("setTo"))
    if task_cls == "SetFloat":
        return "设置[%s = %s]" % (_val(p, "valueA"), _val(p, "valueB"))
    if task_cls == "Wait":
        return "等待%s秒" % _val(p, "waitTime")
    if task_cls == "AiUnitSuicide":
        return "自杀/销毁"
    if task_cls == "AiStartNarrativeService":
        return "启用叙事合集"
    if node_cls == "SubTree":
        return "子树→%s" % (_val(p, "_subTree") or "未指定")
    if task_cls is None:
        return node_cls or "?"
    extra = ", ".join("%s=%s" % (k, _val(p, k)) for k in list(p)[:3] if not k.startswith("_"))
    return "%s(%s)" % (task_cls, extra)


def _int(v):
    try:
        return int(str(v))
    except (TypeError, ValueError):
        return -999


def load(path):
    lines = io.open(path, encoding="utf-8").read().split("\n")
    blocks, _ = _split_blocks(lines)

    # _nodes 顺序即节点 id；_connections 顺序即连线
    nodes_start = None
    for idx, line in enumerate(lines):
        if line.strip() == "_nodes:":
            nodes_start = idx + 1
            break
    if nodes_start is None:
        raise SystemExit("不是 BehaviourTree 资产：找不到 _nodes 段")

    node_rids = []
    i = nodes_start
    while i < len(lines) and lines[i].startswith("    - rid:"):
        node_rids.append(lines[i].split("rid:")[1].strip())
        i += 1

    conn_rids = []
    while i < len(lines) and not lines[i].strip().startswith("_connections:"):
        i += 1
    i += 1
    while i < len(lines) and lines[i].startswith("    - rid:"):
        conn_rids.append(lines[i].split("rid:")[1].strip())
        i += 1

    nodes = {}
    for node_id, rid in enumerate(node_rids):
        block = blocks.get(rid, "")
        cls = _class_of(block)
        fields = _parse_fields(block)
        task_cls = None
        task_fields = {}
        for holder in ("_action:", "_condition:"):
            if holder in block:
                m = re.search(r"rid: (\d+)", block.split(holder, 1)[1])
                if m:
                    tb = blocks.get(m.group(1), "")
                    task_cls = _class_of(tb)
                    task_fields = _parse_fields(tb)
                break
        pos = POS_RE.search(block)
        nodes[node_id] = {
            "id": node_id,
            "type": cls,
            "fields": fields,
            "task": task_cls,
            "task_fields": task_fields,
            "position": {"x": float(pos.group(1)), "y": float(pos.group(2))} if pos else None,
            "children": [],
        }

    for rid in conn_rids:
        block = blocks.get(rid, "")
        src = re.search(r"_sourceNodeID: (\d+)", block)
        dst = re.search(r"_targetNodeID: (\d+)", block)
        if src and dst and int(src.group(1)) in nodes:
            nodes[int(src.group(1))]["children"].append(int(dst.group(1)))

    # 子节点顺序以连线顺序为准（NodeCanvas 的 port 顺序 = 连线顺序），不要按坐标排
    dangling = [c for n in nodes.values() for c in n["children"] if c not in nodes]
    return nodes, dangling


def decorate_label(node):
    cls = node["type"]
    fields = node["fields"]
    if cls == "Filter":
        return "Filter·限次%s次(cd=%s)" % (_val(fields, "maxCount"), _val(fields, "coolDownTime"))
    if cls == "Timeout":
        return "Timeout·%s秒内(返回%s)" % (_val(fields, "timeout"), fields.get("_timeout_return"))
    if cls == "Repeater":
        return "Repeater·循环(mode=%s)" % fields.get("repeaterMode")
    if cls == "Interruptor":
        return "Interruptor·中断[%s]" % _label(node["task"], node["task_fields"])
    if cls == "Parallel":
        return "Parallel(policy=%s)" % fields.get("policy")
    if cls in ("ActionNode", "ConditionNode", "SubTree"):
        return _label(node["task"], node["task_fields"], node_cls=cls)
    return cls


def render(nodes):
    lines = []

    def walk(node_id, depth, seen):
        if node_id in seen or node_id not in nodes:
            return
        node = nodes[node_id]
        lines.append("%s#%d %s" % ("  " * depth, node_id, decorate_label(node)))
        for child in node["children"]:
            walk(child, depth + 1, seen | {node_id})

    walk(0, 0, frozenset())
    return lines


def main():
    ap = argparse.ArgumentParser(description="离线打印 NodeCanvas 行为树大纲")
    ap.add_argument("asset", help="BehaviourTree .asset 路径")
    ap.add_argument("--json", action="store_true", help="输出 JSON 而不是文本大纲")
    args = ap.parse_args()

    if not os.path.exists(args.asset):
        raise SystemExit("文件不存在: %s" % args.asset)

    nodes, dangling = load(args.asset)
    if args.json:
        print(json.dumps({"nodes": nodes, "dangling_children": dangling},
                         ensure_ascii=False, indent=1))
        return

    out = render(nodes)
    print("\n".join(out))
    reached = len(out)
    print("\n--- 节点 %d，根可达 %d ---" % (len(nodes), reached))
    if dangling:
        print("警告：有连线指向不存在的节点 id: %s" % sorted(set(dangling)))
    if reached < len(nodes):
        print("提示：有 %d 个节点从根不可达（可能是孤立子图或旧版本残留）" % (len(nodes) - reached))


if __name__ == "__main__":
    sys.exit(main())
```

### add_buff_rows_v3.py（加 buff 表行，公式感知）

路径：`D:\WorkSpace\ProjectXYY\.workbuddy\add_buff_rows_v3.py`

```python
# -*- coding: utf-8 -*-
"""给 buff 表（大表或小表）追加一行：zip/XML 手术，**公式感知**。

为什么不能用 openpyxl 保存：项目 xlsx 带 externalLinks / calcChain / printerSettings，
openpyxl 保存会写坏它们（Excel 报「已修复外部公式引用」）。

为什么克隆行要处理 <f>：大表 W 列是共享公式 <f t="shared" ref="W10:W41" si="0">，
整行克隆会让同一个 si 锚点出现两次 → Excel 判定损坏、弹修复。

用法：
    import add_buff_rows_v3 as m
    m.add_row(m.BIG, {"A":("num","100155"), "C":("str","名字"), "K":("num","100155"),
                      "Q":("num","10000"), "CL":("str","GE_xxx")})
"""
import re
import shutil
import zipfile

BIG = r"D:/WorkSpace/ProjectXYY/client/dev/design/original_excel/BUFF/global_buff_战斗.xlsx"
SMALL = r"D:/WorkSpace/ProjectXYY/client/dev/design/excel/buff/buff_战斗/global_buff_ResBuff.xlsx"
SHEET = "xl/worksheets/sheet1.xml"

TEMPLATE_ID = "100150"


def col_idx(col):
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch) - 64)
    return n


def add_row(path, changes, template_id=TEMPLATE_ID, sheet=SHEET):
    z = zipfile.ZipFile(path)
    names = z.namelist()
    parts = {n: z.read(n) for n in names}
    z.close()

    sst = parts["xl/sharedStrings.xml"].decode("utf-8")
    sis = re.findall(r"<si>.*?</si>", sst, re.S)
    plain = ["".join(re.findall(r"<t[^>]*>(.*?)</t>", si, re.S)) for si in sis]
    added = []

    def sst_index(text):
        esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if esc in plain:
            return plain.index(esc)
        sis.append("<si><t>%s</t></si>" % esc)
        plain.append(esc)
        added.append(esc)
        return len(sis) - 1

    sh = parts[sheet].decode("utf-8")

    # 按 buff_id 找模板行
    src_no = src_xml = None
    for m in re.finditer(r'<row[^>]*r="(\d+)"[^>]*>.*?</row>', sh, re.S):
        body = m.group(0)
        a = re.search(r'<c[^>]*r="A%s"[^>]*>(.*?)</c>' % m.group(1), body, re.S)
        if not a:
            continue
        v = re.search(r"<v>(.*?)</v>", a.group(1), re.S)
        if v and v.group(1) == template_id:
            src_no, src_xml = m.group(1), body
            break
    assert src_xml, "找不到模板行 %s" % template_id

    new_row = max(int(r) for r in re.findall(r'<row[^>]*r="(\d+)"', sh)) + 1
    assert ('<row r="%d"' % new_row) not in sh

    cells = {}
    for m in re.finditer(r'<c\s[^>]*?r="([A-Z]+)%s"(?:[^>]*?/>|[^>]*?>.*?</c>)' % src_no, src_xml, re.S):
        cells[m.group(1)] = m.group(0)

    out = []
    for col in sorted(set(cells) | set(changes), key=col_idx):
        base = cells.get(col)
        ref = "%s%d" % (col, new_row)
        s = re.search(r'\bs="(\d+)"', base) if base else None
        s_attr = ' s="%s"' % s.group(1) if s else ""

        kind, val = changes.get(col, (None, None))
        if kind == "str":
            out.append('<c r="%s"%s t="s"><v>%d</v></c>' % (ref, s_attr, sst_index(val)))
        elif kind == "num":
            out.append('<c r="%s"%s><v>%s</v></c>' % (ref, s_attr, val))
        else:
            # 原样搬；带公式的降级为静态值（关键）
            if re.search(r"<f[\s>]", base):
                v = re.search(r"<v>(.*?)</v>", base, re.S)
                cached = v.group(1) if v else ""
                if 't="str"' in base:
                    out.append('<c r="%s"%s t="s"><v>%d</v></c>' % (ref, s_attr, sst_index(cached)))
                else:
                    out.append('<c r="%s"%s><v>%s</v></c>' % (ref, s_attr, cached))
            else:
                out.append(re.sub(r'\br="[A-Z]+%s"' % src_no, 'r="%s"' % ref, base, count=1))

    row_attrs = re.search(r"<row([^>]*)>", src_xml).group(1)
    row_attrs = re.sub(r'\br="\d+"', 'r="%d"' % new_row, row_attrs)
    row_xml = "<row%s>%s</row>" % (row_attrs, "".join(out))

    if added:
        sst = sst.replace("</sst>", "".join("<si><t>%s</t></si>" % a for a in added) + "</sst>", 1)
        parts["xl/sharedStrings.xml"] = sst.encode("utf-8")

    sh = sh.replace("</sheetData>", row_xml + "</sheetData>", 1)
    od = re.search(r'<dimension ref="([A-Z]+)(\d+):([A-Z]+)(\d+)"', sh)
    if od:
        sh = sh.replace(od.group(0), '<dimension ref="A1:%s%d"' % (od.group(3), new_row), 1)
    parts[sheet] = sh.encode("utf-8")

    # count 必须 = 全工作簿 t="s" 引用总数（不是新增字符串数）
    total = 0
    for n in names:
        if re.match(r"xl/worksheets/sheet\d+\.xml$", n):
            total += len(re.findall(rb'<c[^>]*\st="s"', parts[n]))
    sst2 = parts["xl/sharedStrings.xml"].decode("utf-8")
    sst2 = re.sub(r'(<sst[^>]*\b)count="\d+"', lambda m: m.group(1) + 'count="%d"' % total, sst2, count=1)
    sst2 = re.sub(r'uniqueCount="\d+"', 'uniqueCount="%d"' % sst2.count("<si>"), sst2, count=1)
    parts["xl/sharedStrings.xml"] = sst2.encode("utf-8")

    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as o:
        for n in names:
            o.writestr(n, parts[n])
    shutil.move(tmp, path)
    print("  ok row=%d count=%d uniq=%d 新字符串=%d" % (new_row, total, sst2.count("<si>"), len(added)))


if __name__ == "__main__":
    # 100155 / 100156 示例（按需改）
    add_row(BIG, {"A": ("num", "100155"), "C": ("str", "天落地重击·循环表现"),
                  "K": ("num", "100155"), "Q": ("num", "10000"),
                  "CL": ("str", "GE_BuffSkygroundHeavy")})
```

### make_buff_cue_playables.py（生成 buff cue 的 .playable）

路径：`D:\WorkSpace\ProjectXYY\.workbuddy\make_buff_cue_playables.py`

```python
# -*- coding: utf-8 -*-
"""按现有 playable 的结构，生成 buff cue 的 Timeline 源文件（.playable + .meta）。

模板：time_action_line/fabao_hs/fabao_guard_crack_cue.playable
生成对象：PlayableAsset(11400000) / GroupTrack(-100) / AnimTrack(-200) / AnimAsset(-30x)

必须用 python 文件执行，不要 bash heredoc —— MSYS 会把字符串里的 \n 改成 /n。
"""
import io
import os
import re
import uuid

ROOT = r"D:/WorkSpace/ProjectXYY/client/unity"
SRC = ROOT + "/Assets/design/public_editor/time_action_line/fabao_hs/fabao_guard_crack_cue.playable"
NL = chr(10)


def load(p):
    return io.open(p, "rb").read().decode("utf-8").replace(chr(13) + NL, NL)


def block(s, fid):
    m = re.search(r"--- !u!\d+ &" + re.escape(fid) + NL + r".*?(?=" + NL + r"--- !u!|\Z)", s, re.S)
    return m.group(0).rstrip(NL)


def main():
    s = load(SRC)
    play = block(s, "11400000")
    group = block(s, "-4327312769502938788")
    track = block(s, "-4770497930935347186")
    asset = block(s, "-1984848072215656907")

    # 只取第一条 clip 作为模板
    clips_start = track.index("  m_Clips:" + NL) + len("  m_Clips:" + NL)
    clips_end = track.index("  m_Markers:", clips_start)
    body = track[clips_start:clips_end]
    second = body.find("  - m_Version: 1", 1)
    CLIP_BODY = body if second < 0 else body[:second]
    assert CLIP_BODY.startswith("  - m_Version: 1"), "clip 模板提取失败"

    # 动画 guid（formal/actor/animation/<组>/<模型>/anim_clip/<name>.anim 的 .meta）
    ANIM = {
        "knock": "7cf702ec57bb1074997a186e86705e74",       # ani_comm_hurt_knock_back_loop @pc0201
        "sg_start": "88765f0f23d00dd4691e5de60c07bd3b",    # ani_comm_skyground_heavy_1_start @pc0201
        "sg_loop": "cc9a0ab09b72713408159d2b57c2bcd2",     # ani_comm_skyground_heavy_1_loop @pc0201
    }

    def make_asset(aid, name, guid, infinite, apply_motion):
        a = asset.replace("&" + "-1984848072215656907", "&" + str(aid), 1)
        a = re.sub(r"(  m_Name: ).*", lambda m: m.group(1) + name, a, count=1)
        a = re.sub(r"(  _infinite: )\d", lambda m: m.group(1) + str(infinite), a, count=1)
        a = re.sub(r"(  _normal_clip: \{fileID: )\d+(, guid: )\w+",
                   lambda m: m.group(1) + "7400000" + m.group(2) + guid, a, count=1)
        # _apply_motion 的 _value 用索引定位（正则会踩嵌套缩进）
        k = a.index("  _apply_motion:")
        v = a.index("_value: ", k)
        e = a.index(NL, v)
        a = a[:v] + "_value: %d" % apply_motion + a[e:]
        return a

    def make_clip(start, dur, aid, display):
        c = CLIP_BODY
        c = re.sub(r"(" + NL + r"    m_Start: )[\d.]+", lambda m: m.group(1) + str(start), c, count=1)
        c = re.sub(r"(" + NL + r"    m_Duration: )[\d.]+", lambda m: m.group(1) + str(dur), c, count=1)
        c = re.sub(r"(m_Asset: \{fileID: )-?\d+", lambda m: m.group(1) + str(aid), c, count=1)
        c = re.sub(NL + r"    m_DisplayName: [^" + NL + r"]*", NL + "    m_DisplayName: " + display, c, count=1)
        return c

    def build(path, cue_name, clips):
        gid, tid = -100, -200
        parts = []

        p = re.sub(r"(  m_Name: ).*", lambda m: m.group(1) + cue_name, play, count=1)
        p = re.sub(r"  m_Tracks:" + NL + r"(  - \{fileID: -?\d+\}" + NL + r")+",
                   "  m_Tracks:" + NL + "  - {fileID: %d}" % gid + NL, p, count=1)
        parts.append(p)

        g = re.sub(r"(  m_Name: ).*", lambda m: m.group(1) + '"\\u52A8\\u4F5C"', group, count=1)
        g = re.sub(r"  m_Children:" + NL + r"(  - \{fileID: -?\d+\}" + NL + r")+",
                   "  m_Children:" + NL + "  - {fileID: %d}" % tid + NL, g, count=1)
        g = re.sub(r"^--- !u!114 &-?\d+", "--- !u!114 &%d" % gid, g, count=1, flags=re.M)
        parts.append(g)

        t = re.sub(r"  m_Parent: \{fileID: -?\d+\}", "  m_Parent: {fileID: %d}" % gid, track, count=1)
        head_i = t.index("  m_Clips:" + NL)
        tail_i = t.index("  m_Markers:", head_i)
        new_clips = "  m_Clips:" + NL + "".join(make_clip(c[0], c[1], c[2], c[3]) for c in clips)
        t = t[:head_i] + new_clips + t[tail_i:]
        # clip 生成后再统一改 ParentTrack（clip 模板里带的是旧 track id）
        t = re.sub(r"m_ParentTrack: \{fileID: -?\d+\}", "m_ParentTrack: {fileID: %d}" % tid, t)
        t = re.sub(r"^--- !u!114 &-?\d+", "--- !u!114 &%d" % tid, t, count=1, flags=re.M)
        parts.append(t)

        for (start, dur, aid, disp, guid, inf, mot, name) in clips:
            parts.append(make_asset(aid, name, guid, inf, mot))

        out = "%YAML 1.1" + NL + "%TAG !u! tag:unity3d.com,2011:" + NL + NL.join(parts) + NL
        io.open(path, "wb").write(out.replace(NL, chr(13) + NL).encode("utf-8"))

        meta = ("fileFormatVersion: 2" + NL + "guid: %s" % uuid.uuid4().hex + NL +
                "DefaultImporter:" + NL + "  externalObjects: {}" + NL + "  userData: " + NL +
                "  assetBundleName: " + NL + "  assetBundleVariant: " + NL)
        io.open(path + ".meta", "wb").write(meta.replace(NL, chr(13) + NL).encode("utf-8"))
        print("生成 %s  (%d 字节, %d clips)" % (path.split("/")[-1], len(out), len(clips)))

    outdir = ROOT + "/Assets/design/public_editor/time_action_line/buff"
    os.makedirs(outdir, exist_ok=True)

    build(outdir + "/buff_100156.playable", "buff_100156",
          [(0, 0.033333335, -301, "ani_comm_hurt_knock_back_loop", ANIM["knock"], 1, 0, "AnimAsset")])

    build(outdir + "/buff_100155.playable", "buff_100155",
          [(0, 1, -302, "ani_comm_skyground_heavy_1_start", ANIM["sg_start"], 0, 1, "AnimAsset"),
           (1, 0.033333335, -303, "ani_comm_skyground_heavy_1_loop", ANIM["sg_loop"], 1, 0, "AnimAsset(Clone)")])


if __name__ == "__main__":
    main()
```
