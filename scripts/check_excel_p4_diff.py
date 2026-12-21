#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Excel 改表 / 导表后与 P4 基准版单元格级语义 Diff 硬门禁。

用途：
  拦截导表/改表工具静默删行、删列、清空已有单元格、sharedStrings 错位污染无关行，
  或“为了消除报错而改坏无关表内容”的事故，确保 CL 内所有 Excel 改动 100% 仅服务于当次 feature。

默认红线（命中即返回非 0）：
  1. 基准工作表被删除（DELETED_SHEET）
  2. 表头列被删除或改名（DELETED_COLUMN）
  3. 已有数据行被删除（DELETED_ROWS，除非 --allow-delete 明确放行）
  4. 已有非空单元格被清空（WIPED_CELLS，除非 --allow-wipe 明确放行）
  5. 工作表非空单元格总数净减少（CONTENT_SHRINKAGE，除非 --allow-shrink 明确放行）
  6. 若传入 --allow-ids，出现范围外 ID 的新增/修改/删除（OUT_OF_SCOPE_ID）
  7. 已有公式单元格被静态化或丢失 <f>（FORMULA_DROPPED，除非 --allow-formula-drop 明确放行）；小表（excel/）含公式直接报错
"""
from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
import tempfile
import warnings
import xml.etree.ElementTree as ET
import zipfile
from typing import Any

import openpyxl


def norm_val(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, str):
        return v if v != "" else None
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        if math.isnan(v):
            return "NaN"
        if v.is_integer():
            return int(v)
        return round(v, 9)
    return v


def vals_equal(a: Any, b: Any) -> bool:
    na, nb = norm_val(a), norm_val(b)
    if na == nb:
        return True
    if isinstance(na, (int, float)) and isinstance(nb, (int, float)):
        return abs(float(na) - float(nb)) < 1e-6
    return False


def col_letter(idx: int) -> str:
    n = idx + 1
    out = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def col_num(col: str) -> int:
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch) - 64)
    return n


def load_workbook_formulas(path: str) -> dict[str, dict[int, set[str]]]:
    """扫描工作簿全部工作表 XML，返回 {sheet_name: {row_1based: {col_letter, ...}}}。"""
    ns_m = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns_r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    res: dict[str, dict[int, set[str]]] = {}
    with zipfile.ZipFile(path, "r") as z:
        names = set(z.namelist())
        if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
            return res
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rmap = {e.attrib["Id"]: e.attrib["Target"] for e in rels}
        for sh in wb.findall(f".//{{{ns_m}}}sheet"):
            sname = sh.attrib.get("name", "")
            rid = sh.attrib.get(f"{{{ns_r}}}id", "")
            raw_t = rmap.get(rid, "").lstrip("/")
            key = raw_t if raw_t.startswith("xl/") else "xl/" + raw_t
            fmap: dict[int, set[str]] = {}
            if key in names:
                root = ET.fromstring(z.read(key))
                for row in root.findall(f".//{{{ns_m}}}sheetData/{{{ns_m}}}row"):
                    rn_s = row.attrib.get("r")
                    if not rn_s:
                        continue
                    rn = int(rn_s)
                    cols: set[str] = set()
                    for c in row:
                        if c.find(f"{{{ns_m}}}f") is not None:
                            ref = c.attrib.get("r", "")
                            m = re.match(r"([A-Z]+)", ref)
                            if m:
                                cols.add(m.group(1))
                    if cols:
                        fmap[rn] = cols
            res[sname] = fmap
    return res


def count_formula_cells(fmap: dict[int, set[str]]) -> int:
    return sum(len(cols) for cols in fmap.values())


def p4_run(args: list[str], cwd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["p4", "-C", "utf8"] + args,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )


def collect_cl_excel_entries(cl: str, workspace: str) -> list[tuple[str, str, str, str]]:
    """返回 [(depotFile, haveRev, headRev, localPath), ...]"""
    r = p4_run(["opened", "-c", cl], workspace)
    depot_files: list[str] = []
    for line in r.stdout.splitlines():
        if line.startswith("//"):
            depot = line.split("#", 1)[0]
            if depot.lower().endswith((".xlsx", ".xlsm")):
                depot_files.append(depot)
    if not depot_files:
        return []
    return resolve_depot_entries(depot_files, workspace)


def resolve_depot_entries(paths: list[str], workspace: str) -> list[tuple[str, str, str, str]]:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as tf:
        for p in paths:
            tf.write(p + "\n")
        arg_path = tf.name
    try:
        r = p4_run(["-x", arg_path, "fstat", "-T", "depotFile,haveRev,headRev,clientFile,action"], workspace)
    finally:
        os.unlink(arg_path)

    entries: list[tuple[str, str, str, str]] = []
    cur: dict[str, str] = {}
    for line in r.stdout.splitlines() + [""]:
        if line.startswith("... "):
            parts = line[4:].split(" ", 1)
            if len(parts) == 2:
                cur[parts[0]] = parts[1].strip()
        elif cur:
            if cur.get("depotFile"):
                entries.append((
                    cur["depotFile"],
                    cur.get("haveRev", ""),
                    cur.get("headRev", ""),
                    cur.get("clientFile", ""),
                ))
            cur = {}
    return entries


def export_p4_rev(depot_file: str, rev: str, dst_path: str, workspace: str) -> None:
    spec = f"{depot_file}#{rev}" if rev else depot_file
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as tf:
        tf.write(spec + "\n")
        arg_path = tf.name
    try:
        r = p4_run(["-x", arg_path, "print", "-q", "-o", dst_path], workspace)
    finally:
        os.unlink(arg_path)
    if r.returncode != 0 or not os.path.exists(dst_path):
        raise RuntimeError(f"p4 print 失败 ({spec}): {r.stderr.strip()}")


def load_workbook_grid(path: str) -> dict[str, list[tuple[Any, ...]]]:
    sheets: dict[str, list[tuple[Any, ...]]] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            for name in wb.sheetnames:
                ws = wb[name]
                rows: list[tuple[Any, ...]] = []
                for row in ws.iter_rows(values_only=True):
                    # 去掉尾部的纯 None，避免空格式列制造噪声
                    end = len(row)
                    while end > 0 and norm_val(row[end - 1]) is None:
                        end -= 1
                    rows.append(tuple(row[:end]))
                # 去掉尾部纯空行
                while rows and len(rows[-1]) == 0:
                    rows.pop()
                sheets[name] = rows
        finally:
            wb.close()
    return sheets


def detect_table_layout(rows: list[tuple[Any, ...]]) -> tuple[int | None, int]:
    """检测 ProjectXYY 标准策划表头行（0-based）与数据起始行（0-based）。
    标准格式：R1='程序英文名', R4(idx=3)=英文字段名, R5+(idx>=4)=数据或类型行。
    若非标准配置表，返回 (None, 0) 走网格坐标比对。
    """
    if len(rows) >= 5:
        r0 = str(rows[0][0]).strip() if rows[0] and rows[0][0] is not None else ""
        r3 = [str(c).strip() if c is not None else "" for c in rows[3]] if len(rows) > 3 else []
        if r0 == "程序英文名" or (r3 and r3[0].lower() in ("id", "buff_id", "tid", "key", "skill_id")):
            # 判断第 5 行（idx=4）是否为类型声明行（int/string）或中文注释行
            data_start = 4
            for probe in (4, 5, 6):
                if probe < len(rows) and rows[probe]:
                    c0 = norm_val(rows[probe][0])
                    if isinstance(c0, str) and c0.lower() in ("int", "uint", "long", "string", "float", "bool", "double"):
                        data_start = probe + 1
                    elif c0 is None and probe == data_start:
                        # 如 ResWeapon 第 6 行为中文备注且 A6=None
                        data_start = probe + 1
            return 3, data_start
    return None, 0


def key_str(v: Any) -> str:
    nv = norm_val(v)
    return "" if nv is None else str(nv).strip()


def diff_sheet_keyed(
    sname: str,
    base_rows: list[tuple[Any, ...]],
    local_rows: list[tuple[Any, ...]],
    hdr_idx: int,
    data_start: int,
    allow_delete: set[str],
    allow_wipe: bool,
    allow_ids: set[str] | None,
    max_samples: int,
    base_fmap: dict[int, set[str]],
    local_fmap: dict[int, set[str]],
    allow_formula_drop: bool,
) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    details: list[str] = []

    base_hdr = [str(c).strip() if c is not None else "" for c in (base_rows[hdr_idx] if hdr_idx < len(base_rows) else ())]
    local_hdr = [str(c).strip() if c is not None else "" for c in (local_rows[hdr_idx] if hdr_idx < len(local_rows) else ())]

    # 1. 元信息区（R1..data_start）与表头列完整性检查
    for ri in range(min(data_start, max(len(base_rows), len(local_rows)))):
        br = base_rows[ri] if ri < len(base_rows) else ()
        lr = local_rows[ri] if ri < len(local_rows) else ()
        for ci in range(max(len(br), len(lr))):
            bv = br[ci] if ci < len(br) else None
            lv = lr[ci] if ci < len(lr) else None
            if vals_equal(bv, lv):
                continue
            nbv, nlv = norm_val(bv), norm_val(lv)
            if ri == hdr_idx and nbv not in (None, "#"):
                errors.append(f"DELETED_OR_CHANGED_COLUMN({sname} col {col_letter(ci)}): '{nbv}' -> '{nlv or ''}'")
            elif nbv is not None and nlv is None:
                errors.append(f"HEADER_META_WIPED({sname}!{col_letter(ci)}{ri + 1}): {nbv!r} -> None")
            else:
                details.append(f"  [~HDR] {sname}!{col_letter(ci)}{ri + 1}: {nbv!r} -> {nlv!r}")

    def build_key_map(rows: list[tuple[Any, ...]]) -> dict[str, tuple[int, tuple[Any, ...]]]:
        km: dict[str, tuple[int, tuple[Any, ...]]] = {}
        dup_cnt: dict[str, int] = {}
        for r_idx in range(data_start, len(rows)):
            row = rows[r_idx]
            if not row:
                continue
            k = key_str(row[0]) if row else ""
            if not k:
                # 无主键的注释/分隔行按行号保留跟踪
                k = f"@ROW_{r_idx + 1}"
            if k in km:
                dup_cnt[k] = dup_cnt.get(k, 1) + 1
                k = f"{k}#dup{dup_cnt[k]}"
            km[k] = (r_idx + 1, row)
        return km

    base_map = build_key_map(base_rows)
    local_map = build_key_map(local_rows)

    deleted_keys = [k for k in base_map if k not in local_map]
    added_keys = [k for k in local_map if k not in base_map]
    common_keys = [k for k in base_map if k in local_map]

    # 2. 删行红线
    disallowed_del = [k for k in deleted_keys if k not in allow_delete and not k.startswith("@ROW_")]
    if disallowed_del:
        errors.append(
            f"DELETED_ROWS({sname}): {len(disallowed_del)} 行被删除 -> {disallowed_del[:max_samples]}"
        )
    row_only_del = [k for k in deleted_keys if k.startswith("@ROW_")]
    if row_only_del:
        details.append(f"  [注] {sname}: {len(row_only_del)} 条无主键行位变动 ({row_only_del[:5]})")

    # 3. 逐行逐格 Diff（含全大表 <f> 公式退化/静态化检查）
    mod_rows = 0
    wiped_cells: list[str] = []
    changed_cells: list[str] = []
    out_of_scope: list[str] = []
    dropped_formula_cnt = 0
    dropped_formula_samples: list[str] = []

    for ri in range(data_start):
        rn = ri + 1
        lost = sorted(base_fmap.get(rn, set()) - local_fmap.get(rn, set()), key=col_num)
        if lost:
            dropped_formula_cnt += len(lost)
            dropped_formula_samples.append(f"{sname} 表头R{rn}: -{len(lost)}公式({','.join(lost[:4])}{'..' if len(lost) > 4 else ''})")

    for k in added_keys:
        rnum, row = local_map[k]
        preview = " | ".join(str(norm_val(c)) for c in row[:6] if norm_val(c) is not None)
        details.append(f"  [+ADD] {sname} R{rnum} id={k}: {preview[:120]}")
        if allow_ids is not None and not k.startswith("@ROW_") and k not in allow_ids:
            out_of_scope.append(f"+{k}")

    for k in common_keys:
        b_rnum, b_row = base_map[k]
        l_rnum, l_row = local_map[k]
        lost_f = sorted(base_fmap.get(b_rnum, set()) - local_fmap.get(l_rnum, set()), key=col_num)
        if lost_f:
            dropped_formula_cnt += len(lost_f)
            if len(lost_f) > 4:
                dropped_formula_samples.append(
                    f"{sname} id={k} R{b_rnum}: -{len(lost_f)}公式({','.join(lost_f[:4])}..)"
                )
            else:
                dropped_formula_samples.append(
                    f"{sname} id={k} R{b_rnum}: -{len(lost_f)}公式({','.join(lost_f)})"
                )
            if allow_ids is not None and not k.startswith("@ROW_") and k not in allow_ids:
                out_of_scope.append(f"~{k}(公式丢失)")
        max_c = max(len(b_row), len(l_row))
        row_diffs: list[str] = []
        for ci in range(max_c):
            bv = b_row[ci] if ci < len(b_row) else None
            lv = l_row[ci] if ci < len(l_row) else None
            if vals_equal(bv, lv):
                continue
            cname = base_hdr[ci] if ci < len(base_hdr) and base_hdr[ci] else col_letter(ci)
            if cname == "#":
                cname = f"{col_letter(ci)}(#)"
            nbv, nlv = norm_val(bv), norm_val(lv)
            desc = f"{col_letter(ci)}({cname}): {nbv!r} -> {nlv!r}"
            row_diffs.append(desc)
            if nbv is not None and nlv is None:
                wiped_cells.append(f"{sname} id={k} R{b_rnum} {desc}")
        if row_diffs:
            mod_rows += 1
            if len(changed_cells) < max_samples:
                changed_cells.append(f"  [~MOD] {sname} id={k} (R{b_rnum}->R{l_rnum}): " + "; ".join(row_diffs[:8]))
            if allow_ids is not None and not k.startswith("@ROW_") and k not in allow_ids:
                out_of_scope.append(f"~{k}")

    for line in changed_cells:
        details.append(line)
    if mod_rows > len(changed_cells):
        details.append(f"  ... 其余 {mod_rows - len(changed_cells)} 个修改行已省略")

    if wiped_cells and not allow_wipe:
        errors.append(
            f"WIPED_CELLS({sname}): {len(wiped_cells)} 个已有非空单元格被清空 -> {wiped_cells[:max_samples]}"
        )

    if out_of_scope:
        errors.append(
            f"OUT_OF_SCOPE_ID({sname}): 命中范围外 ID ({len(out_of_scope)}个) -> {out_of_scope[:max_samples]}"
        )

    if dropped_formula_cnt and not allow_formula_drop:
        b_ftot = count_formula_cells(base_fmap)
        l_ftot = count_formula_cells(local_fmap)
        errors.append(
            f"FORMULA_DROPPED({sname}): {dropped_formula_cnt} 个公式被静态化/丢失 ({b_ftot} -> {l_ftot}) -> {dropped_formula_samples[:max_samples]}"
        )

    stats = {
        "added": len([k for k in added_keys if not k.startswith("@ROW_")]),
        "deleted": len(disallowed_del),
        "modified_rows": mod_rows,
        "wiped_cells": len(wiped_cells),
        "dropped_formulas": dropped_formula_cnt,
    }
    return errors, details, stats


def diff_sheet_grid(
    sname: str,
    base_rows: list[tuple[Any, ...]],
    local_rows: list[tuple[Any, ...]],
    allow_wipe: bool,
    max_samples: int,
    base_fmap: dict[int, set[str]],
    local_fmap: dict[int, set[str]],
    allow_formula_drop: bool,
) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    details: list[str] = []
    max_r = max(len(base_rows), len(local_rows))
    mod_cells = 0
    wiped: list[str] = []
    dropped_f_cnt = 0
    dropped_f_samples: list[str] = []
    for rn, bcols in sorted(base_fmap.items()):
        lost = sorted(bcols - local_fmap.get(rn, set()), key=col_num)
        if lost:
            dropped_f_cnt += len(lost)
            dropped_f_samples.append(f"{sname}!R{rn}: -{len(lost)}公式({','.join(lost[:4])}{'..' if len(lost) > 4 else ''})")
    for ri in range(max_r):
        br = base_rows[ri] if ri < len(base_rows) else ()
        lr = local_rows[ri] if ri < len(local_rows) else ()
        max_c = max(len(br), len(lr))
        for ci in range(max_c):
            bv = br[ci] if ci < len(br) else None
            lv = lr[ci] if ci < len(lr) else None
            if vals_equal(bv, lv):
                continue
            mod_cells += 1
            nbv, nlv = norm_val(bv), norm_val(lv)
            ref = f"{col_letter(ci)}{ri + 1}"
            if len(details) < max_samples:
                details.append(f"  [~AUX] {sname}!{ref}: {nbv!r} -> {nlv!r}")
            if nbv is not None and nlv is None:
                wiped.append(f"{sname}!{ref}: {nbv!r} -> None")
    if wiped and not allow_wipe:
        errors.append(f"WIPED_CELLS({sname}): {len(wiped)} 个辅助表单元格被清空 -> {wiped[:max_samples]}")
    if dropped_f_cnt and not allow_formula_drop:
        errors.append(
            f"FORMULA_DROPPED({sname}): {dropped_f_cnt} 个辅助表公式被静态化/丢失 ({count_formula_cells(base_fmap)} -> {count_formula_cells(local_fmap)}) -> {dropped_f_samples[:max_samples]}"
        )
    return errors, details, {"added": 0, "deleted": 0, "modified_rows": mod_cells, "wiped_cells": len(wiped), "dropped_formulas": dropped_f_cnt}


def count_non_empty(rows: list[tuple[Any, ...]]) -> int:
    return sum(1 for r in rows for c in r if norm_val(c) is not None)


def diff_excel_against_p4(
    depot_file: str,
    have_rev: str,
    head_rev: str,
    local_path: str,
    workspace: str,
    base_rev_mode: str,
    allow_delete: set[str],
    allow_wipe: bool,
    allow_shrink: bool,
    allow_formula_drop: bool,
    allow_ids: set[str] | None,
    max_samples: int,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    lines: list[str] = []

    if not os.path.exists(local_path):
        return [f"LOCAL_FILE_MISSING: {local_path}"], lines

    if have_rev and head_rev and have_rev != head_rev:
        errors.append(f"STALE_FILE: haveRev=#{have_rev} != headRev=#{head_rev}（禁止在过期版本上改表）")

    target_rev = head_rev if base_rev_mode == "head" else (have_rev or head_rev)
    if not target_rev or target_rev == "0":
        lines.append(f"  [NEW_FILE] P4 尚无历史版本，跳过 Diff 对比")
        return errors, lines

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tf:
        base_tmp = tf.name
    try:
        export_p4_rev(depot_file, target_rev, base_tmp, workspace)
        base_sheets = load_workbook_grid(base_tmp)
        base_formulas = load_workbook_formulas(base_tmp)
    finally:
        if os.path.exists(base_tmp):
            os.unlink(base_tmp)

    local_sheets = load_workbook_grid(local_path)
    local_formulas = load_workbook_formulas(local_path)
    norm_path = local_path.replace("\\", "/")
    is_small_table = "/excel/" in norm_path and "/original_excel/" not in norm_path

    for sname in base_sheets:
        if sname not in local_sheets:
            errors.append(f"DELETED_SHEET: 工作表 '{sname}' 在本地丢失！")

    for sname in local_sheets:
        if sname not in base_sheets:
            lines.append(f"  [+NEW_SHEET] {sname} (rows={len(local_sheets[sname])})")

    for sname, b_rows in base_sheets.items():
        if sname not in local_sheets:
            continue
        l_rows = local_sheets[sname]
        b_cells = count_non_empty(b_rows)
        l_cells = count_non_empty(l_rows)
        b_fmap = base_formulas.get(sname, {})
        l_fmap = local_formulas.get(sname, {})
        b_f = count_formula_cells(b_fmap)
        l_f = count_formula_cells(l_fmap)

        if is_small_table and l_f > 0:
            errors.append(f"SMALL_TABLE_HAS_FORMULAS({sname}): 小表禁止含公式，检测到 {l_f} 条 <f>")

        if l_cells < b_cells and not allow_shrink:
            errors.append(
                f"CONTENT_SHRINKAGE({sname}): 非空单元格数净减少 {b_cells} -> {l_cells} (Δ={l_cells - b_cells})"
            )

        hdr_idx, data_start = detect_table_layout(b_rows)
        if hdr_idx is not None:
            s_errs, s_details, st = diff_sheet_keyed(
                sname, b_rows, l_rows, hdr_idx, data_start,
                allow_delete, allow_wipe, allow_ids, max_samples,
                b_fmap, l_fmap, allow_formula_drop,
            )
        else:
            s_errs, s_details, st = diff_sheet_grid(
                sname, b_rows, l_rows, allow_wipe, max_samples,
                b_fmap, l_fmap, allow_formula_drop,
            )
        errors.extend(s_errs)
        if s_details or s_errs or b_cells != l_cells or b_f != l_f:
            f_part = f", formulas {b_f}->{l_f}" if (b_f > 0 or l_f > 0) else ""
            lines.append(
                f"  Sheet '{sname}': rows {len(b_rows)}->{len(l_rows)}, "
                f"cells {b_cells}->{l_cells} (Δ={l_cells - b_cells:+d}){f_part}, "
                f"+{st['added']} / -{st['deleted']} / ~{st['modified_rows']} rows"
            )
            lines.extend(s_details)

    if not lines and not errors:
        lines.append("  (单元格语义内容与 P4 基准完全一致，无数据变化)")
    return errors, lines


def main() -> int:
    parser = argparse.ArgumentParser(
        description="对比本地 Excel 大/小表与 P4 基准版的单元格级语义 Diff（防导表误删内容/越界改表）"
    )
    parser.add_argument("files", nargs="*", help="待对比的本地或 depot Excel 路径")
    parser.add_argument("--cl", help="自动提取指定 pending CL 内的全部 Excel 表")
    parser.add_argument("--workspace", default=os.getcwd(), help="Perforce 工作区根目录")
    parser.add_argument("--base", choices=("have", "head"), default="have", help="P4 对比基准版本（默认 have）")
    parser.add_argument("--allow-ids", help="允许本次变更的 ID 白名单（逗号分隔）；设置后命中范围外 ID 直接报错")
    parser.add_argument("--allow-delete", default="", help="本次明确允许删除的行 ID（逗号分隔）")
    parser.add_argument("--allow-wipe", action="store_true", help="显式放行清空已有非空单元格（默认禁止）")
    parser.add_argument("--allow-shrink", action="store_true", help="显式放行非空单元格总数净减少（默认禁止）")
    parser.add_argument("--allow-formula-drop", action="store_true", help="显式放行大表公式被静态化/丢失（默认禁止，仅外链脱离静态化时经披露放行）")
    parser.add_argument("--max-samples", type=int, default=30, help="每张表最多打印的变更样本数（默认 30）")
    args = parser.parse_args()

    entries: list[tuple[str, str, str, str]] = []
    if args.cl:
        entries.extend(collect_cl_excel_entries(args.cl, args.workspace))
    if args.files:
        entries.extend(resolve_depot_entries(args.files, args.workspace))
    if not entries:
        parser.print_help()
        return 2

    # 去重
    seen: set[str] = set()
    uniq_entries = []
    for e in entries:
        if e[0] not in seen:
            seen.add(e[0])
            uniq_entries.append(e)

    allow_delete = {x.strip() for x in args.allow_delete.split(",") if x.strip()}
    allow_ids = {x.strip() for x in args.allow_ids.split(",") if x.strip()} if args.allow_ids else None

    failed = 0
    for depot, have_rev, head_rev, local_path in uniq_entries:
        rel = os.path.relpath(local_path, args.workspace) if local_path else depot
        try:
            errs, details = diff_excel_against_p4(
                depot, have_rev, head_rev, local_path, args.workspace,
                args.base, allow_delete, args.allow_wipe, args.allow_shrink,
                args.allow_formula_drop, allow_ids, args.max_samples,
            )
        except Exception as exc:
            errs = [f"DIFF_EXEC_ERR: {type(exc).__name__}: {exc}"]
            details = []

        tag = "FAIL" if errs else "PASS"
        print(f"[{tag}] {rel} (#{have_rev}/{head_rev})")
        for d in details:
            print(d)
        for e in errs:
            print(f"  ERROR: {e}")
        if errs:
            failed += 1

    print(f"\nP4 语义 Diff 汇总: 检查 {len(uniq_entries)} 个表, 失败 {failed} 个")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
