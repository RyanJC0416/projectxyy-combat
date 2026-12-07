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

BIG = r"/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/dev/design/original_excel/BUFF/global_buff_战斗.xlsx"
SMALL = r"/Volumes/UnityMac/WorkSpace_Ryan_Mac/client/dev/design/excel/buff/buff_战斗/global_buff_ResBuff.xlsx"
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
