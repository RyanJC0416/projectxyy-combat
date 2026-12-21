#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""改表 / 导表 OOXML 硬自检脚本：拦截 Excel 报损坏、ContentType 缺失、公式残留与 sharedStrings 错位。"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import warnings
import zipfile
import xml.etree.ElementTree as ET

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS = {"m": NS_MAIN}


def col_to_num(col: str) -> int:
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch) - 64)
    return n


def is_small_table(path: str) -> bool:
    norm = path.replace("\\", "/").lower()
    return "/excel/" in norm and "/original_excel/" not in norm


def _check_spell_dmg_sheet(
    zf: zipfile.ZipFile,
    names: list[str],
    sst_texts: list[str],
    errors: list[str],
    warns: list[str],
) -> None:
    """Global_法宝战斗_技能.xlsx 伤害页专属硬门禁：拦截直接填静态值、漏公式、静态 BO 与区间过短。"""
    if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
        return
    wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
    rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    rmap = {el.attrib.get("Id", ""): el.attrib.get("Target", "") for el in rels_root}
    ns_r = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    dmg_path = None
    for sh in wb_root.findall(".//m:sheet", NS):
        if sh.attrib.get("name") == "伤害":
            rid = sh.attrib.get(ns_r, "")
            tgt = rmap.get(rid, "").lstrip("/")
            if tgt:
                dmg_path = tgt if tgt.startswith("xl/") else f"xl/{tgt}"
            break
    if not dmg_path or dmg_path not in names:
        return

    raw = zf.read(dmg_path).decode("utf-8", errors="replace")
    sh = ET.fromstring(raw)
    core_cols = [
        "B", "AZ", "BA", "BB", "BC", "BD", "BE", "BF", "BG", "BH", "BI", "BJ", "BK", "BL", "BM", "BN", "BO"
    ]
    gq_cols = ["G", "Q", "AD", "AE"]

    rows_all = sh.findall(".//m:sheetData/m:row", NS)
    max_row = max((int(r.attrib.get("r", "0")) for r in rows_all), default=0)

    # 检查公式汇总区间 $12:$N 是否覆盖到当前最大行
    short_ranges = sorted({
        m.group(0)
        for m in re.finditer(r"\$(?:AL|AO|AP|AQ|AV|AW)\$12:\$(?:AL|AO|AP|AQ|AV|AW)\$(\d+)", raw)
        if int(m.group(1)) < max_row
    })
    if short_ranges:
        errors.append(
            f"SPELL_DMG_RANGE_TOO_SMALL({dmg_path}): 汇总区间未覆盖最大行 R{max_row} -> {short_ranges[:6]}"
        )

    legacy_missing_d = 0
    zero_av_rows: list[str] = []

    for row in rows_all:
        rn = int(row.attrib.get("r", "0"))
        if rn < 12:
            continue
        cells: dict[str, tuple[str | None, str, bool, str | None]] = {}
        for c in row.findall("m:c", NS):
            ref = c.attrib.get("r", "")
            m_ref = re.match(r"^([A-Z]+)\d+$", ref)
            if not m_ref:
                continue
            col = m_ref.group(1)
            t = c.attrib.get("t", "")
            f_el = c.find("m:f", NS)
            v_el = c.find("m:v", NS)
            val: str | None = None
            if v_el is not None and v_el.text is not None:
                if t == "s" and v_el.text.isdigit() and int(v_el.text) < len(sst_texts):
                    val = sst_texts[int(v_el.text)]
                else:
                    val = v_el.text
            cells[col] = (val, t, f_el is not None, f_el.text if f_el is not None else None)

        aid = (cells.get("A", (None, "", False, None))[0] or "").strip()
        if not aid:
            continue
        ao = (cells.get("AO", (None, "", False, None))[0] or "").strip()

        miss_core = [c for c in core_cols if not cells.get(c, (None, "", False, None))[2]]
        if miss_core:
            errors.append(
                f"SPELL_DMG_MISSING_FORMULA(R{rn} id={aid}): 缺失公式列 {miss_core}（严禁直接填静态值或省略 BO）"
            )
        bo_info = cells.get("BO")
        if bo_info and (bo_info[1] == "s" or (not bo_info[2] and bo_info[0])):
            errors.append(
                f"SPELL_DMG_STATIC_BO(R{rn} id={aid}): BO 校验列被写成静态文本 {bo_info[0]!r}（必须为 t=\"str\" 公式）"
            )

        if ao != "":
            miss_gq = [c for c in gq_cols if not cells.get(c, (None, "", False, None))[2]]
            if miss_gq:
                errors.append(
                    f"SPELL_DMG_STATIC_EXPORT_COL(R{rn} id={aid} AO={ao}): 导出列 {miss_gq} 缺少公式"
                )
            if not cells.get("D", (None, "", False, None))[2]:
                if rn >= 646:
                    errors.append(
                        f"SPELL_DMG_MISSING_D(R{rn} id={aid}): 新增行 D 列缺少公式 G{rn}/10000（当前静态值={cells.get('D',(None,))[0]!r}）"
                    )
                else:
                    legacy_missing_d += 1
            if ao in ("普攻", "技能", "强击", "神通"):
                av_raw = cells.get("AV", (None, "", False, None))[0]
                try:
                    av_v = float(av_raw) if av_raw not in (None, "") else 0.0
                except ValueError:
                    av_v = 0.0
                if av_v <= 0:
                    zero_av_rows.append(f"R{rn}({aid})")

        for col, (_val, _t, has_f, f_txt) in cells.items():
            if has_f and f_txt:
                cleaned = re.sub(r"数值参数!\$?[A-Z]+\$?\d+(?::\$?[A-Z]+\$?\d+)?", "", f_txt)
                cleaned = re.sub(r"\$[A-Z]+\$12:\$[A-Z]+\$\d+", "", cleaned)
                rnums = [
                    int(x.group(1))
                    for x in re.finditer(r"(?<![A-Z0-9_])\$?[A-Z]{1,2}\$?(\d+)(?![A-Z0-9_])", cleaned)
                ]
                wrong = [x for x in rnums if x != rn]
                if wrong:
                    errors.append(f"SPELL_DMG_BAD_ROW_REF({col}{rn} id={aid}): 公式引用错位行 {wrong}")

    if legacy_missing_d:
        warns.append(f"SPELL_DMG_LEGACY_MISSING_D: 历史行 R12~R645 有 {legacy_missing_d} 行有档位记录未配 D 列公式")
    if zero_av_rows:
        warns.append(
            f"SPELL_DMG_ZERO_AV: {len(zero_av_rows)} 行 普攻/技能/强击/神通 的 AV(僵直)<=0，请核对真实 Timeline 僵直 -> {', '.join(zero_av_rows[:12])}"
        )


def check_xlsx(path: str, strict: bool = False, skip_spell_dmg: bool = False) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warns: list[str] = []
    if not os.path.exists(path):
        return [f"FILE_NOT_FOUND: {path}"], warns

    small = is_small_table(path)
    try:
        with zipfile.ZipFile(path, "r") as zf:
            bad_zip = zf.testzip()
            if bad_zip is not None:
                errors.append(f"CORRUPT_ZIP_ENTRY: {bad_zip}")
            names = zf.namelist()

            if "[Content_Types].xml" not in names:
                errors.append("MISSING_PART: [Content_Types].xml")
            else:
                ct = zf.read("[Content_Types].xml").decode("utf-8", errors="replace")
                if "openxmlformats-officedocument.sharedStrings+xml" in ct:
                    errors.append(
                        "BAD_CONTENT_TYPE: /xl/sharedStrings.xml 漏写 spreadsheetml."
                    )

            for n in names:
                if not (n.endswith(".xml") or n.endswith(".rels")):
                    continue
                raw = zf.read(n).decode("utf-8", errors="replace")
                try:
                    ET.fromstring(raw)
                except Exception as exc:
                    errors.append(f"XML_PARSE_ERR({n}): {exc}")
                    continue
                if "<?xml version='1.0'" in raw[:60]:
                    warns.append(f"ET_XML_DECL({n}): 非标准单引号 XML 声明（疑似 ElementTree 重写）")
                ns_auto = re.findall(r"xmlns:(ns\d+)=", raw)
                if ns_auto:
                    errors.append(f"ET_AUTO_NS({n}): {sorted(set(ns_auto))}")
                m = re.search(r'mc:Ignorable="([^"]+)"', raw)
                if m:
                    for prefix in m.group(1).split():
                        if f"xmlns:{prefix}=" not in raw:
                            errors.append(
                                f"UNDECLARED_MC_IGNORABLE({n}): mc:Ignorable 引用未声明前缀 '{prefix}'"
                            )

            si_cnt = None
            sst_count_attr = None
            sst_texts: list[str] = []
            if "xl/sharedStrings.xml" in names:
                sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                si_nodes = sst.findall("m:si", NS)
                si_cnt = len(si_nodes)
                sst_texts = ["".join(si.itertext()) for si in si_nodes]
                u_attr = sst.attrib.get("uniqueCount")
                sst_count_attr = sst.attrib.get("count")
                if u_attr is not None and int(u_attr) != si_cnt:
                    errors.append(f"SST_UNIQUE_MISMATCH: attr={u_attr} actual={si_cnt}")

            total_s_refs = 0
            formula_cnt = 0
            for n in names:
                if not (n.startswith("xl/worksheets/sheet") and n.endswith(".xml")):
                    continue
                sh = ET.fromstring(zf.read(n))
                prev_r = 0
                seen_shared_si: dict[str, str] = {}
                for row in sh.findall(".//m:sheetData/m:row", NS):
                    rn = int(row.attrib.get("r", "0"))
                    if rn <= prev_r:
                        errors.append(f"ROW_ORDER({n}): {prev_r} -> {rn}")
                    prev_r = rn
                    prev_c = 0
                    for c in row.findall("m:c", NS):
                        ref = c.attrib.get("r", "")
                        m_ref = re.match(r"^([A-Z]+)(\d+)$", ref)
                        if not m_ref or int(m_ref.group(2)) != rn:
                            errors.append(f"BAD_CELL_REF({n}): row={rn} ref={ref}")
                        else:
                            cnum = col_to_num(m_ref.group(1))
                            if cnum <= prev_c:
                                errors.append(f"COL_ORDER({n}): row={rn} ref={ref}")
                            prev_c = cnum
                        if c.attrib.get("t") == "s":
                            total_s_refs += 1
                            v = c.find("m:v", NS)
                            if si_cnt is None or v is None or v.text is None:
                                errors.append(f"SST_EMPTY_OR_MISSING({n} {ref})")
                            else:
                                idx = int(v.text)
                                if not (0 <= idx < si_cnt):
                                    errors.append(f"SST_OOB({n} {ref}): {idx} >= {si_cnt}")
                        f_el = c.find("m:f", NS)
                        if f_el is not None:
                            formula_cnt += 1
                            if f_el.attrib.get("t") == "shared" and "ref" in f_el.attrib and "si" in f_el.attrib:
                                si_id = f_el.attrib["si"]
                                if si_id in seen_shared_si:
                                    errors.append(
                                        f"DUP_SHARED_FORMULA_SI({n} {ref}): si={si_id} (prev={seen_shared_si[si_id]})"
                                    )
                                seen_shared_si[si_id] = ref

            if sst_count_attr is not None and int(sst_count_attr) != total_s_refs:
                errors.append(f"SST_COUNT_MISMATCH: attr={sst_count_attr} actual={total_s_refs}")
            if small and formula_cnt > 0:
                errors.append(f"SMALL_TABLE_HAS_FORMULAS: count={formula_cnt}")
            if (not small) and (not skip_spell_dmg) and os.path.basename(path) == "Global_法宝战斗_技能.xlsx":
                _check_spell_dmg_sheet(zf, names, sst_texts, errors, warns)
    except Exception as exc:
        errors.append(f"ZIP_OPEN_ERR: {exc}")

    try:
        import openpyxl  # type: ignore

        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                wb = openpyxl.load_workbook(path, data_only=False)
                wb.close()
                for w in caught:
                    warns.append(f"OPENPYXL_WARN: {w.message}")
        except Exception as exc:
            errors.append(f"OPENPYXL_LOAD_ERR: {type(exc).__name__}: {exc}")
    except ImportError:
        warns.append("OPENPYXL_NOT_INSTALLED: 跳过 openpyxl 加载校验")

    if strict and warns:
        errors.extend([f"STRICT({w})" for w in warns])
        warns = []
    return errors, warns


def collect_cl_xlsx(cl: str, workspace: str) -> list[str]:
    depot_files: list[str] = []
    # 优先查 pending CL opened，若无则查 submitted describe
    r_open = subprocess.run(
        ["p4", "-C", "utf8", "opened", "-c", cl],
        cwd=workspace,
        capture_output=True,
        text=True,
    )
    for line in r_open.stdout.splitlines():
        if line.startswith("//"):
            depot = line.split("#", 1)[0]
            if depot.lower().endswith((".xlsx", ".xlsm")):
                depot_files.append(depot)
    if not depot_files:
        r_desc = subprocess.run(
            ["p4", "-C", "utf8", "describe", "-s", cl],
            cwd=workspace,
            capture_output=True,
            text=True,
        )
        for line in r_desc.stdout.splitlines():
            if line.startswith("... //"):
                depot = line.split()[1].split("#", 1)[0]
                if depot.lower().endswith((".xlsx", ".xlsm")):
                    depot_files.append(depot)

    local_files: list[str] = []
    for d in depot_files:
        r_where = subprocess.run(
            ["p4", "-C", "utf8", "where", d],
            cwd=workspace,
            capture_output=True,
            text=True,
        )
        local = ""
        for wl in reversed(r_where.stdout.splitlines()):
            parts = wl.split(" ", 2)
            if len(parts) == 3 and os.path.exists(parts[2].strip()):
                local = parts[2].strip()
                break
        if not local:
            local = os.path.join(workspace, re.sub(r"^//[^/]+/[^/]+/", "", d))
        local_files.append(local)
    return local_files


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 Excel 大/小表 OOXML 结构完整性")
    parser.add_argument("files", nargs="*", help="待检查的 .xlsx/.xlsm 文件路径")
    parser.add_argument("--cl", help="从指定 Perforce CL（pending 或 submitted）自动提取全部 Excel 表")
    parser.add_argument("--workspace", default=os.getcwd(), help="Perforce 工作区根目录")
    parser.add_argument("--strict", action="store_true", help="将警告（ET 声明/openpyxl 警告）也视为失败")
    parser.add_argument("--skip-spell-dmg-rules", action="store_true", help="仅历史归档排障用：跳过伤害页公式完整性门禁")
    args = parser.parse_args()

    targets = list(args.files)
    if args.cl:
        targets.extend(collect_cl_xlsx(args.cl, args.workspace))
    if not targets:
        parser.print_help()
        return 2

    failed = 0
    for fp in targets:
        errs, warns = check_xlsx(fp, strict=args.strict, skip_spell_dmg=args.skip_spell_dmg_rules)
        tag = "FAIL" if errs else ("WARN" if warns else "PASS")
        print(f"[{tag}] {fp}")
        for e in errs:
            print(f"  ERROR: {e}")
        for w in warns:
            print(f"  WARN : {w}")
        if errs:
            failed += 1

    print(f"\n汇总: 检查 {len(targets)} 个表, 失败 {failed} 个")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
