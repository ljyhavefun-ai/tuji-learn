#!/usr/bin/env python3
"""把试卷 / A4 纸 / 讲义的 Markdown 导出为 Word，并做导出后自检。

优先用 pandoc（LaTeX 会转成 Word 原生公式）；没有 pandoc 时用 python-docx 兜底
（公式保留为 LaTeX 文本，会给出警告）。导出后统一设置中文字体，并检查乱码与漏题。

用法：
  python export_docx.py 试卷/专项1.md                 # 输出同目录同名 .docx
  python export_docx.py 试卷/*.md -o 导出/
  python export_docx.py A4.md --a4-two-column          # 窄边距、两栏、小字号
退出码：0 成功且自检无错误；1 有失败或自检错误。
"""
import argparse
import glob
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import docx
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from docx.shared import Pt, Cm
except ImportError:
    docx = None

RE_Q = re.compile(r"^###\s*(\d+)[\.．、]?\s*(.*)$")
RE_TAG = re.compile(r"【[^】]*】")

RE_MATH = re.compile(r"\$\$.+?\$\$|\$[^$]+\$", re.S)


def read_text(path):
    data = Path(path).read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


def stem_key(s):
    """题干开头的指纹：去掉标记和公式（pandoc 会把公式转成 Word 公式，纯文本里取不到）。"""
    return norm(RE_MATH.sub("", RE_TAG.sub("", s)))[:12]


def norm(s):
    return re.sub(r"[\s\$，。、；：:,.;（）()\[\]【】“”\"'！!？?*_`#>]", "", s).lower()


def set_font(style, east, west="Times New Roman", size=None, bold=None):
    style.font.name = west
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), east)
    rfonts.set(qn("w:ascii"), west)
    rfonts.set(qn("w:hAnsi"), west)
    if size:
        style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold


def style_doc(path, a4):
    d = docx.Document(path)
    st = d.styles
    body = 9 if a4 else 12  # 小四 = 12pt
    for name in ("Normal", "Body Text", "First Paragraph", "Compact", "Block Text"):
        if name in [s.name for s in st]:
            set_font(st[name], "宋体", size=body)
    for name, size in (("Title", 18 if not a4 else 12), ("Heading 1", 16 if not a4 else 11),
                       ("Heading 2", 14 if not a4 else 10), ("Heading 3", 12 if not a4 else 9)):
        if name in [s.name for s in st]:
            set_font(st[name], "黑体", size=size, bold=True)
    for sec in d.sections:
        if a4:
            sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
            for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
                setattr(sec, side, Cm(1.2))
            cols = sec._sectPr.find(qn("w:cols"))
            if cols is None:
                cols = OxmlElement("w:cols")
                sec._sectPr.append(cols)
            cols.set(qn("w:num"), "2")
            cols.set(qn("w:space"), "340")
    d.save(path)


def fallback_convert(md_text, out):
    d = docx.Document()
    for line in md_text.splitlines():
        s = line.rstrip()
        if not s:
            continue
        if s.startswith("# "):
            d.add_heading(s[2:], level=0)
        elif s.startswith("## "):
            d.add_heading(s[3:], level=1)
        elif s.startswith("### "):
            d.add_heading(s[4:], level=2)
        elif s.startswith(">"):
            p = d.add_paragraph()
            p.add_run(s.lstrip("> ")).italic = True
        else:
            p = d.add_paragraph()
            parts = re.split(r"(\*\*[^*]+\*\*)", s)
            for part in parts:
                if part.startswith("**") and part.endswith("**"):
                    p.add_run(part[2:-2]).bold = True
                elif part:
                    p.add_run(part)
    d.save(out)


def verify(md_text, out):
    errs, warns = [], []
    d = docx.Document(out)
    texts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            texts.extend(c.text for c in row.cells)
    full = "\n".join(texts)
    if "�" in full or "□" in full:
        errs.append("导出件里有乱码或缺字方框（导出视觉缺陷）")
    nfull = norm(full)
    qs = [m.group(2) for m in map(RE_Q.match, md_text.splitlines()) if m]
    lost = [q for q in qs if len(stem_key(q)) >= 4 and stem_key(q) not in nfull]
    if lost:
        errs.append(f"{len(lost)}/{len(qs)} 道题的题干在导出件里找不到，例如：{lost[0][:20]}")
    heads = [l for l in md_text.splitlines() if re.match(r"^#{1,2}\s", l)]
    miss_h = [h for h in heads if len(stem_key(h)) >= 4 and stem_key(h)[:10] not in nfull]
    if miss_h:
        errs.append(f"有 {len(miss_h)} 个标题在导出件里找不到，例如：{miss_h[0]}")
    return errs, warns, len(qs)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Markdown → Word 导出与自检")
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--outdir", help="输出目录，默认与源文件同目录")
    ap.add_argument("--a4-two-column", action="store_true", help="A4 纸排版：窄边距、两栏、小字号")
    a = ap.parse_args()

    if docx is None:
        print("需要 python-docx：pip install python-docx")
        return 1
    pandoc = shutil.which("pandoc")
    files = sorted({f for p in a.inputs for f in (glob.glob(p) or [p])})
    bad = 0
    for f in files:
        src = Path(f)
        if not src.exists():
            print(f"✗ 找不到 {src}")
            bad += 1
            continue
        outdir = Path(a.outdir) if a.outdir else src.parent
        outdir.mkdir(parents=True, exist_ok=True)
        out = outdir / (src.stem + ".docx")
        md = read_text(src)
        warns = []
        if pandoc:
            r = subprocess.run([pandoc, str(src), "-f", "markdown+tex_math_dollars", "-o", str(out)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode != 0:
                print(f"✗ {src.name}：pandoc 失败：{r.stderr.strip()[:300]}")
                bad += 1
                continue
            if r.stderr.strip():
                warns.append("pandoc 提示：" + r.stderr.strip()[:200])
            engine = "pandoc"
        else:
            fallback_convert(md, out)
            engine = "python-docx 兜底"
            if "$" in md:
                warns.append("没有 pandoc，公式以 LaTeX 文本保留，没有转成 Word 公式；"
                             "安装 pandoc 后重新导出，或在 Word 里手工转换")
        style_doc(out, a.a4_two_column)
        errs, w2, nq = verify(md, out)
        warns += w2
        mark = "✗" if errs else "✓"
        print(f"{mark} {src.name} → {out}（{engine}，{nq} 道题）")
        for e in errs:
            print(f"    错误：{e}")
        for w in warns:
            print(f"    警告：{w}")
        bad += bool(errs)
    print("\n提醒：脚本只能查乱码和漏题；公式渲染效果、分页截断仍需打开文件目视检查（A4 第 2 项）。")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
