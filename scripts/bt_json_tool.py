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
