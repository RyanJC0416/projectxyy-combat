---
name: xyy-memory-sync
description: ProjectXYY 部门记忆增量同步技能（默认非常态加载）。仅当用户明确要求“同步部门记忆”“刷新部门 mem”“把最近对话并进部门记忆”或输入 /xyy-memory-sync 时触发：运行 scan_convs.py 提取新增 UnityMac 对话与产物，按内容重合度蒸馏合入 ~/.gemini/projectxyy-studio/departments/<dept>/MEMORY.md。
---

# ProjectXYY 部门记忆增量同步工作流（`xyy-memory-sync`）

> 若 `~/.gemini/projectxyy-studio/INDEX.md` 尚不存在（本机还未初始化过部门），请先按 `xyy-swarm` 技能的「第零步：首次冷启动初始化」完成全量扫描建部，再使用本技能做日常增量同步。

## 1. 扫描新增对话

运行 SOP 插件内置扫描脚本，提取上次蒸馏日期以来的 `UnityMac` 新增对话与产物摘要（优先走 `ConversationService`，不可达时自动降级本地只读 SQLite）：

```bash
python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/scan_convs.py \
  --since <YYYY-MM-DD> \
  --out-dir /tmp/xyy_mem_sync
```

> 先读 `~/.gemini/projectxyy-studio/INDEX.md` 确认上次蒸馏日期；全量盘点可省略 `--since`。

## 2. 按真实内容而非标题归类（允许切分同源分叉长对话）

阅读 `/tmp/xyy_mem_sync/unitymac_conv_digest.md`，按 7 大专注部门单一职责归类：
- `xyy-skill-gas`：玩家/法宝/功法/护身技能、GAS/Timeline/FlowCanvas/Buff/打断/蓄力
- `xyy-boss-ai`：Boss/NPC 行为树、纯 Buff 护盾、进脱战、战斗 CS 阻断、开场演出、死亡表现
- `xyy-numeric`：数值架构、伤害表 22 公式列、成长/怪物曲线、护身 5SA、TTK、Excel OOXML 手术
- `xyy-placement-qa`：投放扫描、战斗/系统拆责、交付三硬门禁终审、QAGM、资源冗余扫雷
- `xyy-audio-narrative`：凡尘劫知识库、铁则第 13 条文风台词起名、TTS/Wwise 语音、`narrative_config`
- `xyy-combat-ux`：纯策划机制案、战斗 HUD 蓝图、屏幕后效交互原型、竞品体验研究
- `xyy-mac-toolchain`：`XYY_Mac_Helper`、Mac 补丁、原生打包、P4/PSP/BinTools/OOXML 急救、MCP/Antigravity 环境

## 3. 增量合入与防膨胀护栏

1. 对有实质新增的部门，将新沉淀合入 `~/.gemini/projectxyy-studio/departments/<dept>/MEMORY.md`（不进 P4，不进 Git 仓）。
2. **只留高价值长期记忆**：保留新拍板原则、精确路径/ID/列名/版本号、可复发踩坑（症状→根因→对策）与最新基线；剔除已提交旧 CL 流水账与过时路径。
3. **跨部门口径核对**：检查本次更新是否影响其他部门认知（如工具下线、审计项修复、改表变零改表），同步更新受影响部门的 `MEMORY.md` 与 `INDEX.md`。
4. **严格控长**：每份 `MEMORY.md` 维持 **≤180 行**；若某部门核心职责/红线变动，同步更新 `~/.gemini/projectxyy-studio/agent-briefs/<dept>.md` 前置摘要。
