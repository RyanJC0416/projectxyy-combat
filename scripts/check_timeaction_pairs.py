#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查 TimeAction 资产 (.asset) 与 Timeline 源文件 (.playable) 是否成对且 _name 一致。"""
import glob
import os
import re
import sys

DEFAULT_ROOT = "/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/unity"
ROOT = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ROOT
ASSETS = os.path.join(ROOT, "Assets/design/public_assets/time_action")
PLAYS = os.path.join(ROOT, "Assets/design/public_editor/time_action_line")


def stem(p):
    return os.path.splitext(os.path.basename(p))[0]


def main():
    assets = {stem(p): p for p in glob.glob(ASSETS + "/*.asset")}
    plays = {stem(p): p for p in glob.glob(PLAYS + "/**/*.playable", recursive=True)}

    orphan_asset = sorted(set(assets) - set(plays))
    orphan_play = sorted(set(plays) - set(assets))

    print("== 只有 .asset，没有 .playable（违规，必须补源）==")
    for n in orphan_asset:
        print("  ", n, "->", assets[n])

    print("== 只有 .playable，没有 .asset（未导出）==")
    for n in orphan_play:
        print("  ", n, "->", plays[n])

    bad = []
    for n, p in sorted(assets.items()):
        with open(p, "rb") as f:
            s = f.read().decode("utf-8", "ignore")
        m = re.search(r"_name:\s*(\S+)", s)
        if m and m.group(1) != n:
            bad.append((n, m.group(1), p))

    print("== _name 与文件名不一致（加载会失败）==")
    for n, real, p in bad:
        print("  file=%s  _name=%s  %s" % (n, real, p))

    print(
        "\n汇总: .asset=%d, .playable=%d, 缺源=%d, 未导出=%d, _name不一致=%d"
        % (len(assets), len(plays), len(orphan_asset), len(orphan_play), len(bad))
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
