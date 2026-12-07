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
