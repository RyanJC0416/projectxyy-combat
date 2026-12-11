#!/usr/bin/env python3
"""
NodeCanvas BehaviourTree size-aware, zero-overlap compact tree layout tool.

Calibrated to ProjectXYY NodeCanvas icon-mode rendered sizes (20px grid):
- Icon-mode does NOT render `_name` inside node boxes; size is driven by node type,
  task `info` summary width/height, and optional `_comment` box below the node.
- Uses Reingold-Tilford multi-level contour compaction with uniform depth rows,
  strictly preserving `_connections` left-to-right child execution order (`x_inv == 0`)
  and mathematically asserting 0 pairwise AABB overlaps before writing.

Usage:
  python3 bt_layout.py [--dry-run] [--h-gap 40] [--v-gap 60] [--uniform-max] [--fix-clone-name] <path_or_dir>...
"""
import argparse
import math
import pathlib
import re
import sys

TASK_SIZE = {
    'Wait': (120, 64),
    'AiCastGASAbility': (160, 96),
    'AiMonsterStandoffMove': (140, 84),
    'AiMoveFollowUnit': (160, 84),
    'AiGetHostRid': (160, 80),
    'AiGetTargetPos': (180, 80),
    'AiDestroyUnit': (160, 80),
    'CondWorldDisBetweenUnitAndUnit': (260, 68),
    'AiChangeMonsterGeneralSlotFabao': (220, 88),
    'AiSetBossShieldIconCount': (200, 84),
    'AiCreateMonster': (220, 88),
    'AiFindTargetUnit': (220, 84),
    'AiRndMultiPosInRange2D': (220, 84),
    'AiRaiseBattlePerformanceLevelEvent': (220, 84),
    'PickListElementVector3': (220, 84),
    'AiGasHasTag': (220, 80),
    'AiHasBuffByTid': (180, 80),
    'AiAddBuffByTid': (200, 84),
    'AiRemoveBuffByTid': (180, 80),
    'CheckInt': (200, 68),
    'CheckUint64': (200, 68),
    'SetInt': (200, 68),
    'SetVariableString': (220, 68),
    'CondGameMode': (200, 68),
    'ForceLockTargetEventNode': (200, 80),
    'AiMonsterEnterBattleStatus': (200, 84),
}

REF_BLOCK_RE = re.compile(
    r'(?m)^    - rid: (\d+)\n      type: \{class: ([^,]+),.*?\}\n      data:\n(.*?)(?=\n    - rid: |\Z)',
    re.S,
)


def text_w(s: str) -> float:
    return sum(13.0 if ord(c) > 127 else 7.5 for c in s)


def ceil20(v: float) -> int:
    return int(math.ceil(v / 20.0) * 20)


def snap20(v: float) -> int:
    return int(round(v / 20.0) * 20)


def parse_yaml_str(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith('"') and raw.endswith('"'):
        try:
            return eval(raw)
        except Exception:
            return raw.strip('"')
    return raw


SINGLE_LINE_TASKS = {
    'PickListElementVector3',
    'SetInt',
    'CheckInt',
    'CheckUint64',
    'SetVariableString',
    'CondWorldDisBetweenUnitAndUnit',
    'AiChangeMonsterGeneralSlotFabao',
    'AiGasHasTag',
    'AiRaiseBattlePerformanceLevelEvent',
    'AiSetBossShieldIconCount',
}


def estimate_task_size(scls: str, sbody: str) -> tuple[float, float]:
    base_w, base_h = TASK_SIZE.get(scls, (180, 80))
    bvars = [
        '$' + (parse_yaml_str(v).split('#', 1)[1] if '#' in parse_yaml_str(v) else parse_yaml_str(v))
        for v in re.findall(r'_name: ([^\n]+)\n\s*_targetVariableID:', sbody)
        if parse_yaml_str(v)
    ]
    lits = [
        parse_yaml_str(v)
        for v in re.findall(r'_value: ("[^"]+"|[^\n{[\s][^\n]*)', sbody)
        if len(parse_yaml_str(v)) > 2 and not parse_yaml_str(v).replace('.', '').replace('-', '').isdigit()
    ]
    tags = [
        parse_yaml_str(v)
        for v in re.findall(r'_name: ([^\n]+)', sbody)
        if parse_yaml_str(v) and '.' in parse_yaml_str(v)
    ]
    tokens = bvars + lits + tags
    if scls in SINGLE_LINE_TASKS and tokens:
        line_w = text_w(' '.join(tokens)) + 100.0
        base_w = max(base_w, min(line_w, 480.0))
    elif tokens:
        max_tok = max(text_w(x) for x in tokens) + 60.0
        base_w = max(base_w, min(max_tok, 420.0))
    return base_w, base_h


def estimate_node_size(nr: str, refs: dict) -> tuple[int, int]:
    cls, body = refs[nr]
    cm_m = re.search(r'^\s+_comment: (.*?)(?=\n        [a-zA-Z_]|\Z)', body, re.S | re.M)
    comment = parse_yaml_str(re.sub(r'\n\s+', ' ', cm_m.group(1))) if cm_m else ''

    if cls in ('Sequencer', 'Selector', 'Inverter', 'Parallel', 'Optional', 'FlipSelector', 'PrioritySelector', 'ProbabilitySelector'):
        w, h = 100, 48
    elif cls in ('Timeout', 'Filter', 'Repeater', 'Cooldown', 'Guard', 'Iterator', 'Remapper', 'Setter'):
        w, h = 100, 68
    elif cls == 'SubTree':
        w, h = 280, 80
    elif cls.startswith('Switch'):
        w, h = 180, 84
    elif cls in ('ActionNode', 'ConditionNode', 'Interruptor', 'ConditionalEvaluator'):
        w, h = 180, 80
        task_count = 0
        for sr in re.findall(r'rid: (\d+)', body):
            if sr not in refs:
                continue
            scls, sbody = refs[sr]
            if scls in ('ActionList', 'ConditionList'):
                sub_items = re.findall(r'- rid: (\d+)', sbody)
                task_count = max(task_count, len(sub_items))
                w = max(w, 240)
                h = max(h, 48 + 22 * max(1, task_count))
            else:
                tw, th = estimate_task_size(scls, sbody)
                w = max(w if cls in ('Interruptor', 'ConditionalEvaluator') else 100, tw)
                h = max(h if cls in ('Interruptor', 'ConditionalEvaluator') else 60, th)
        if cls in ('Interruptor', 'ConditionalEvaluator'):
            w = max(w, 220)
            h = max(h, 80)
    else:
        w, h = 180, 80

    if comment:
        lines = max(1, math.ceil(text_w(comment) / max(w, 180.0)))
        h += lines * 18 + 18

    return ceil20(w), ceil20(h)


def layout_bt_file(path: pathlib.Path, h_gap: int, v_gap: int, uniform_max: bool, fix_clone_name: bool, dry_run: bool) -> str:
    orig = path.read_text(encoding='utf-8')
    if '_type: NodeCanvas.BehaviourTrees.BehaviourTree' not in orig:
        return f'SKIP {path.name} (not a NodeCanvas BehaviourTree)'

    refs = {}
    for m in REF_BLOCK_RE.finditer(orig):
        refs[m.group(1)] = (m.group(2), m.group(3))

    nm = re.search(r'    _nodes:\n(.*?)    _connections:', orig, re.S)
    cm = re.search(r'    _connections:\n(.*?)    _canvasGroups:', orig, re.S)
    if not nm or not cm:
        return f'SKIP {path.name} (empty _nodes or _connections)'

    node_rids = re.findall(r'rid: (\d+)', nm.group(1))
    conn_rids = re.findall(r'rid: (\d+)', cm.group(1))
    n = len(node_rids)
    if n == 0:
        return f'SKIP {path.name} (0 nodes)'

    children = [[] for _ in range(n)]
    in_deg = [0] * n
    for cr in conn_rids:
        if cr not in refs:
            continue
        _, body = refs[cr]
        sm = re.search(r'_sourceNodeID: (\d+)', body)
        tm = re.search(r'_targetNodeID: (\d+)', body)
        if sm and tm:
            s, d = int(sm.group(1)), int(tm.group(1))
            children[s].append(d)
            in_deg[d] += 1

    roots = [i for i, deg in enumerate(in_deg) if deg == 0]
    if not roots:
        raise RuntimeError(f'{path.name}: cycle detected (no root node)')

    sizes = [estimate_node_size(nr, refs) for nr in node_rids]
    if uniform_max:
        max_w = max(w for w, _ in sizes)
        max_h = max(h for _, h in sizes)
        sizes = [(max_w, max_h) for _ in sizes]

    depths = [0] * n
    visited = set()

    def calc_depth(u: int, d: int):
        visited.add(u)
        depths[u] = d
        for c in children[u]:
            if c not in visited:
                calc_depth(c, d + 1)

    for r in roots:
        calc_depth(r, 0)

    max_d = max(depths)
    level_max_h = [0] * (max_d + 1)
    for u in range(n):
        level_max_h[depths[u]] = max(level_max_h[depths[u]], sizes[u][1])
    level_y = [0] * (max_d + 1)
    for d in range(1, max_d + 1):
        level_y[d] = ceil20(level_y[d - 1] + level_max_h[d - 1] + v_gap)

    def layout_subtree(u: int):
        w_u = sizes[u][0]
        d_u = depths[u]
        ch = children[u]
        if not ch:
            return {u: 0}, {d_u: 0}, {d_u: w_u}

        sub_results = [layout_subtree(c) for c in ch]
        offsets = [0]
        merged_L = dict(sub_results[0][1])
        merged_R = dict(sub_results[0][2])

        for j in range(1, len(ch)):
            _, L_j, R_j = sub_results[j]
            min_shift = None
            for d in set(merged_R.keys()) & set(L_j.keys()):
                req = merged_R[d] + h_gap - L_j[d]
                if min_shift is None or req > min_shift:
                    min_shift = req
            prev_req = offsets[j - 1] + sizes[ch[j - 1]][0] + h_gap
            shift = ceil20(max(min_shift if min_shift is not None else prev_req, prev_req))
            offsets.append(shift)
            for d, lx in L_j.items():
                val = shift + lx
                if d not in merged_L or val < merged_L[d]:
                    merged_L[d] = val
            for d, rx in R_j.items():
                val = shift + rx
                if d not in merged_R or val > merged_R[d]:
                    merged_R[d] = val

        c0_center = offsets[0] + sizes[ch[0]][0] / 2.0
        ck_center = offsets[-1] + sizes[ch[-1]][0] / 2.0
        u_x = snap20((c0_center + ck_center) / 2.0 - w_u / 2.0)

        rel_x = {u: 0}
        new_L = {d_u: 0}
        new_R = {d_u: w_u}
        for j, (sub_x, _, _) in enumerate(sub_results):
            dx = offsets[j] - u_x
            for node_id, nx in sub_x.items():
                rel_x[node_id] = nx + dx
        for d, lx in merged_L.items():
            new_L[d] = lx - u_x
        for d, rx in merged_R.items():
            new_R[d] = rx - u_x
        return rel_x, new_L, new_R

    # Layout primary root at x=0, any orphan roots cleanly to the right
    pos_x = {}
    forest_right = None
    for idx, r in enumerate(roots):
        rel_x, L_r, R_r = layout_subtree(r)
        if idx == 0:
            shift = 0
        else:
            min_l = min(L_r.values())
            shift = ceil20(forest_right + h_gap * 2 - min_l)
        for nid, nx in rel_x.items():
            pos_x[nid] = nx + shift
        r_max = max(R_r.values()) + shift
        forest_right = r_max if forest_right is None else max(forest_right, r_max)

    pos = [(pos_x[u], level_y[depths[u]]) for u in range(n)]

    # Strict zero-overlap (with 20px extra clearance) and monotonic child X-order assertions
    for i in range(n):
        x1, y1 = pos[i]
        w1, h1 = sizes[i]
        for j in range(i + 1, n):
            x2, y2 = pos[j]
            w2, h2 = sizes[j]
            assert (x1 + w1 + 20 <= x2 or x2 + w2 + 20 <= x1 or y1 + h1 + 20 <= y2 or y2 + h2 + 20 <= y1), \
                f'{path.name}: overlap between node {i} and {j}'
    for u in range(n):
        ch = children[u]
        for k in range(len(ch) - 1):
            a, b = ch[k], ch[k + 1]
            assert pos[a][0] + sizes[a][0] < pos[b][0], f'{path.name}: child X-order violation {a} vs {b}'

    xs = [p[0] for p in pos]
    x_max = max(pos[i][0] + sizes[i][0] for i in range(n))
    y_max = max(pos[i][1] + sizes[i][1] for i in range(n))
    summary = f'{"DRY" if dry_run else "OK "} {path.name:42s} | N={n:3d} roots={len(roots)} | span={x_max - min(xs):5.0f}x{y_max:<4.0f} | overlaps=0 x_inv=0'
    if dry_run:
        return summary

    out = orig
    if fix_clone_name:
        out = re.sub(r'(?m)^  m_Name: .*$', f'  m_Name: {path.stem}', out, count=1)

    out, t_cnt = re.subn(
        r'(?m)^    _translation: \{x: [^,]+, y: [^}]+\}$',
        '    _translation: {x: 600, y: 100}',
        out,
        count=1,
    )
    assert t_cnt == 1, f'{path.name}: _translation line not found'

    rid_to_pos = {node_rids[i]: pos[i] for i in range(n)}
    pieces = []
    last = 0
    replaced = 0
    for m in REF_BLOCK_RE.finditer(out):
        rid = m.group(1)
        if rid in rid_to_pos:
            nx, ny = rid_to_pos[rid]
            new_block, p_cnt = re.subn(
                r'(?m)^        _position: \{x: [^,]+, y: [^}]+\}$',
                f'        _position: {{x: {nx}, y: {ny}}}',
                m.group(0),
                count=1,
            )
            assert p_cnt == 1, f'{path.name}: _position missing in node rid {rid}'
            pieces.append(out[last:m.start()])
            pieces.append(new_block)
            last = m.end()
            replaced += 1
    pieces.append(out[last:])
    new_text = ''.join(pieces)
    assert replaced == n, f'{path.name}: replaced {replaced} != {n}'
    assert len(new_text.splitlines()) == len(orig.splitlines()), f'{path.name}: line count changed'
    path.write_text(new_text, encoding='utf-8')
    return summary


def collect_targets(inputs: list[str]) -> list[pathlib.Path]:
    files = []
    for raw in inputs:
        p = pathlib.Path(raw)
        if p.is_dir():
            for f in sorted(p.rglob('*.asset')):
                if not f.stem.endswith('_BB') and not f.stem.startswith('bb_'):
                    files.append(f)
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(raw)
    return files


def main():
    ap = argparse.ArgumentParser(description='Size-aware compact zero-overlap NodeCanvas BT layout tool')
    ap.add_argument('paths', nargs='+', help='BehaviourTree .asset file(s) or folder(s)')
    ap.add_argument('--dry-run', action='store_true', help='Compute and verify layout without writing files')
    ap.add_argument('--h-gap', type=int, default=40, help='Horizontal gap between sibling nodes/contours (px, default 40)')
    ap.add_argument('--v-gap', type=int, default=60, help='Vertical gap between depth rows (px, default 60)')
    ap.add_argument('--uniform-max', action='store_true', help='Use the max node size across the tree as a uniform box size')
    ap.add_argument('--fix-clone-name', action='store_true', help='Also normalize m_Name to file stem (strip stacked (Clone))')
    args = ap.parse_args()

    targets = collect_targets(args.paths)
    if not targets:
        print('No .asset files found.', file=sys.stderr)
        sys.exit(1)

    for f in targets:
        print(layout_bt_file(f, args.h_gap, args.v_gap, args.uniform_max, args.fix_clone_name, args.dry_run))


if __name__ == '__main__':
    main()
