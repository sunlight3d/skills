#!/usr/bin/env python3
"""Đọc file Word (.docx) đề Toán -> danh sách câu hỏi (HTML, giữ công thức OMML).

Quy ước file Word (như bộ "10 bài hình không gian"):
  - Đoạn bắt đầu bằng "Câu N." (có thể kèm "[Nguồn đề] – Dạng toán: ..." rồi xuống dòng mới tới đề).
  - Các đoạn tiếp theo bắt đầu "a)", "b)", "c)" là các ý nhỏ.
  - Dừng ở đoạn có hình vẽ (drawing) / "LỜI GIẢI" / "Câu" kế tiếp.
Phần nguồn đề + dạng toán + mức độ bị BỎ.
"""
import re
import html
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"

FUNCS = "sin|cos|tan|cot|log|ln|lim|max|min"


def _fmt_math_text(t):
    t = t.replace("⟂", "⊥")
    t = re.sub(r"\s*=\s*", " = ", t)
    t = re.sub(r",(?=\S)", ", ", t)
    out, pos = [], 0
    for m in re.finditer(rf"({FUNCS})|([A-Za-zα-ωΑ-Ω]+)", t):
        out.append(html.escape(t[pos:m.start()]))
        if m.group(1):
            out.append(html.escape(m.group(1)))
        else:
            out.append(f"<i>{html.escape(m.group(2))}</i>")
        pos = m.end()
    out.append(html.escape(t[pos:]))
    return "".join(out)


def _plain(el):
    return "".join(t.text or "" for t in el.iter(M + "t"))


def _val(el, name, default):
    c = el.find(M + name) if el is not None else None
    if c is None:
        return default
    return c.attrib.get(M + "val", default)


def math_html(el):
    tag = el.tag
    if tag == M + "r":
        return "".join(_fmt_math_text(t.text or "") for t in el.findall(M + "t"))
    if tag.endswith("Pr") and tag.startswith(M):
        return ""
    if tag == M + "d":
        dpr = el.find(M + "dPr")
        beg = _val(dpr, "begChr", "(")
        end = _val(dpr, "endChr", ")")
        sep = _val(dpr, "sepChr", "|")
        inner = html.escape(sep).join(math_html(e) for e in el.findall(M + "e"))
        return f"{html.escape(beg)}{inner}{html.escape(end)}"
    if tag == M + "rad":
        deg = el.find(M + "deg")
        e = el.find(M + "e")
        d = math_html(deg) if deg is not None else ""
        return (f"<sup>{d}</sup>" if d else "") + f'√<span class="bar">{math_html(e)}</span>'
    if tag == M + "f":
        return (f'<span class="frac"><span class="num">{math_html(el.find(M + "num"))}</span>'
                f'<span class="den">{math_html(el.find(M + "den"))}</span></span>')
    if tag in (M + "sSup", M + "sSub", M + "sSubSup"):
        base = math_html(el.find(M + "e"))
        res = base
        sub, sup = el.find(M + "sub"), el.find(M + "sup")
        if sub is not None:
            res += f"<sub>{math_html(sub)}</sub>"
        if sup is not None:
            p = _plain(sup)
            res += html.escape(p) if p in ("′", "'", "″") else f"<sup>{math_html(sup)}</sup>"
        return res
    if tag == M + "acc":
        return f'<span class="hat">{math_html(el.find(M + "e"))}</span>'
    if tag == M + "bar":
        return f'<span class="bar">{math_html(el.find(M + "e"))}</span>'
    return "".join(math_html(c) for c in el)


def _runs_html(p):
    """Trả về list các dòng (HTML) của 1 đoạn (tách theo <w:br>)."""
    lines, cur = [], []
    for child in p:
        if child.tag == W + "r":
            for sub in child:
                if sub.tag == W + "t":
                    cur.append(html.escape(sub.text or ""))
                elif sub.tag == W + "br":
                    lines.append("".join(cur))
                    cur = []
        elif child.tag in (M + "oMath", M + "oMathPara"):
            cur.append(math_html(child))
    lines.append("".join(cur))
    return lines


def _text(p):
    return "".join(t.text or "" for t in p.iter() if t.tag in (W + "t", M + "t"))


def _strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def parse_questions(docx_path):
    with zipfile.ZipFile(docx_path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    paras = root.findall(".//" + W + "p")
    qs, i, n = {}, 0, len(paras)
    while i < n:
        txt = _text(paras[i]).strip()
        m = re.match(r"^Câu\s+(\d+)\s*[.:]", txt)
        if not m or int(m.group(1)) in qs:
            i += 1
            continue
        num = int(m.group(1))
        lines = _runs_html(paras[i])
        # bỏ dòng nguồn đề / dạng toán
        stmt = []
        for idx, ln in enumerate(lines):
            plain = _strip_tags(ln)
            if idx == 0 and ("Dạng toán" in plain or re.match(r"^\s*Câu\s+\d+\s*[.:]\s*\[", plain)):
                continue
            stmt.append(ln)
        if not stmt:
            stmt = [""]
        first = re.sub(rf"^\s*Câu\s+{num}\s*[.:]\s*", "", stmt[0])
        stmt[0] = first
        parts = []
        j = i + 1
        while j < n:
            p = paras[j]
            t = _text(p).strip()
            if p.findall(".//" + W + "drawing") or "LỜI GIẢI" in t or re.match(r"^Câu\s+\d+\s*[.:]", t):
                break
            if re.match(r"^[a-hA-H]\)", t):
                ln = " ".join(_runs_html(p)).strip()
                ln = re.sub(r"^\s*([a-hA-H]\))", r'<b>\1</b>', ln)
                parts.append(ln)
            elif t and not parts:
                stmt.append(" ".join(_runs_html(p)))
            j += 1
        qs[num] = {"num": num, "statement": " ".join(s for s in stmt if s.strip()), "parts": parts}
        i = j
    return [qs[k] for k in sorted(qs)]


if __name__ == "__main__":
    import sys, json
    print(json.dumps(parse_questions(sys.argv[1]), ensure_ascii=False, indent=2))
