#!/usr/bin/env python3
"""押题卷与讲义确定性检查（A4 复核与交付前自检脚本）。

覆盖范围：
1. 试卷结构：四件套、来源标记、计算题禁用 AI 自编、题型统计、选择题分布与长短泄题、跨卷去重；
2. 风险自动定级：按题目与解析实质内容识别是否含计算/推导/证明，防止高风险卷误判为低风险；
3. 复核状态一致性：单卷内部状态唯一 ＋ 同工作区 `复核报告.md` / `进度.md` 跨文件状态核对；
4. LaTeX 与链接卫生：跳过代码块、行内代码与美元价格（如 $129.99），检查公式配对、空分子/空分母，以及含省略号的截断假链接；
5. Word 导出自检：乱码、缺字方框与漏题。

用法：
  python check_paper.py 试卷/*.md [--docx 试卷/*.docx] [--workspace .]
  python check_paper.py 讲义/*.md A4纸.md --latex-only
退出码：0 无错误；1 有错误（警告不影响退出码）。
"""
import argparse
import difflib
import glob
import re
import sys
from collections import Counter
from pathlib import Path

PARTS = ["答案", "步骤", "考点", "易错点"]
SECTION_KINDS = [
    ("多选", "多选"), ("多项选择", "多选"),
    ("单选", "单选"), ("单项选择", "单选"), ("选择", "单选"),
    ("填空", "填空"), ("名词解释", "名词解释"), ("判断", "判断"),
    ("简答", "简答"), ("论述", "论述"), ("证明", "证明"),
    ("计算", "计算"), ("分析", "分析"), ("绘图", "计算"), ("图像", "计算"),
]
RE_Q = re.compile(r"^###\s*(\d+)[\.．、]?\s*(.*)$")
RE_SRC = re.compile(r"【(来源[:：][^】]*|AI\s*自编[^】]*|重测[:：][^】]*)】")
RE_OPT = re.compile(r"^\s*([A-H])[\.．、]\s*(.*\S)\s*$")
RE_PART = re.compile(r"^\s*(?:\*\*)?(答案|步骤|考点|易错点)(?:\*\*)?\s*[:：]\s*(.*)$")
RE_META = re.compile(r"^>\s*([^:：]+)[:：]\s*(.*)$")
RE_TAG = RE_SRC

RE_MATH = re.compile(r"\$\$.+?\$\$|\$[^$\n]+\$", re.S)
# 识别正文里的美元标价（如 $129.99、$1,200、$259），禁止回溯截断 $0,0,-p$ 等数学元组
RE_CURRENCY = re.compile(
    r"(?<![\\$A-Za-z0-9}])\$(?:0|[1-9]\d{0,2}(?:,\d{3})*|[1-9]\d*)(?:\.\d{1,2})?"
    r"(?:\s*(?:USD|kWh|M|B|k)\b)?"
    r"(?!(?:[,\d.\$+\-*/=<>^_\\a-zA-Z{}]|\s*[\$+*/=<>^_\\a-zA-Z{}]|\s*-(?!\s*\$)))"
)
# 识别带省略号的截断假链接（如 https://example.com/foo-...）
RE_TRUNC_URL = re.compile(r"https?://[^\s\)>\]\"'`】]+(?:\.\.\.|…)")
RE_SAFE_URL_NOTE = re.compile(r"占位|示例|待核验|未核实|打不开|不可达|搜索可见")

# 识别题目实质是否涉及计算、推导或证明（用于风险自动定级）
RE_CALC_CONTENT = re.compile(
    r"\\frac|\\dfrac|\\int|\\lim|\\sum|\\sqrt|=\s*-?\d+(?:\.\d+)?|"
    r"\d+\s*[×*÷/+\-]\s*\d+\s*=|求极限|求导|导数|积分|微分方程|证明|推导|代入.*得|变为原来的\s*\d+\s*倍"
)

NON_PAPER = re.compile(r"复核报告|出题计划|报告|计划|说明|README", re.I)
RE_FENCE = re.compile(r"^\s*(```|~~~)")
RE_INLINE_CODE = re.compile(r"`[^`\n]*`")


def read_text(path):
    data = Path(path).read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


def norm(s):
    return re.sub(r"[\s\$，。、；：:,.;（）()\[\]【】“”\"'！!？?]", "", s).lower()


def stem_key(s):
    """题干开头的指纹：去掉标记和公式（pandoc 会把公式转成 Word 公式，纯文本里取不到）。"""
    return norm(RE_MATH.sub("", RE_TAG.sub("", s)))[:12]


def strip_escaped(s):
    return s.replace("\\$", "").replace("\\{", "").replace("\\}", "")


def strip_code(text):
    """去掉代码块和行内代码，避免把 $env:VAR、{ } 之类的代码当成公式。"""
    out, fenced = [], False
    for line in text.splitlines():
        if RE_FENCE.match(line):
            fenced = not fenced
            out.append("")
            continue
        out.append("" if fenced else RE_INLINE_CODE.sub(" ", line))
    return "\n".join(out)


def clean_for_math(raw_text):
    """剥离转义符、代码块、行内代码与美元货币金额，保留纯粹待检公式文本。"""
    return RE_CURRENCY.sub(" ", strip_code(strip_escaped(raw_text)))


def latex_issues(raw_text):
    """返回 (errors, warnings)：空分子/空分母与花括号失配记 error，奇数 $ 记 error。"""
    errs = []
    t = clean_for_math(raw_text)
    if t.count("$") % 2:
        errs.append("`$` 数量为奇数，公式定界符可能没配对")
    for seg in RE_MATH.findall(t):
        if seg.count("{") != seg.count("}"):
            errs.append(f"公式里花括号不配对：{seg[:40]}")
        if len(re.findall(r"\\left\b", seg)) != len(re.findall(r"\\right\b", seg)):
            errs.append(f"\\left 与 \\right 数量不一致：{seg[:40]}")
        if re.search(r"\\frac\s*\{\s*\}|\\frac\s*\{[^{}]*\}\s*\{\s*\}", seg):
            errs.append(f"\\frac 的分子或分母为空：{seg[:40]}")
        elif re.search(r"\\frac\s*\{[^{}]*\}(?!\s*\{)", seg):
            errs.append(f"\\frac 可能少了分母：{seg[:40]}")
    return list(dict.fromkeys(errs))


def truncated_url_issues(raw_text):
    """检查把含省略号的截断 URL 当作有效链接写进资料或正文的情况。"""
    hits = []
    for idx, line in enumerate(raw_text.splitlines(), 1):
        m = RE_TRUNC_URL.search(line)
        if m and not RE_SAFE_URL_NOTE.search(line):
            hits.append(f"第 {idx} 行含截断占位链接 `{m.group(0)[:50]}`，却未标注待核验/占位（R1）")
    return hits


def classify_status(text):
    """提取文本片段中出现的复核状态大类集合。"""
    # 排除模板表头说明行，如 `结果（通过 / 不通过 / 未检查 / 不适用）`
    cleaned = "\n".join(
        l for l in text.splitlines()
        if not re.search(r"通过\s*/\s*不通过|状态\s*[（(]", l)
    )
    groups = {
        "未复核": r"(?<!经独立)(?:尚未|未)复核",
        "不通过": r"不通过",
        "已通过·独立复核": r"已通过\s*[·・]\s*独立复核",
        "自查通过·未经独立复核": r"自查通过\s*[·・]\s*未经独立复核|自查通过",
        "已通过（未注明是否独立复核）": r"(?:已|全部)通过(?!\s*[·・]\s*独立复核)",
    }
    return [g for g, rx in groups.items() if re.search(rx, cleaned)]


def primary_status_bucket(status_str):
    """将单条状态文本归一为标准桶名，供跨文件比对。"""
    if not status_str:
        return "未写"
    if re.search(r"不通过", status_str):
        return "不通过"
    if re.search(r"(?<!经独立)(?:尚未|未)复核", status_str):
        return "未复核"
    if re.search(r"已通过\s*[·・]\s*独立复核", status_str):
        return "已通过·独立复核"
    if re.search(r"自查通过", status_str):
        return "自查通过·未经独立复核"
    if re.search(r"(?:已|全部)通过", status_str):
        return "已通过（未注明是否独立复核）"
    return "其它"


class Q:
    def __init__(self, paper, section, kind, num, head):
        self.paper, self.section, self.kind, self.num = paper, section, kind, num
        self.head = head
        self.body = []
        self.options = {}
        self.parts = {}
        self.tags = RE_SRC.findall(head)

    @property
    def label(self):
        return f"{self.paper.short} {self.section} 第{self.num}题"

    def finish(self):
        stem_lines = [RE_SRC.sub("", self.head)]
        cur = None
        for line in self.body:
            m = RE_PART.match(line)
            if m:
                cur = m.group(1)
                self.parts[cur] = m.group(2).strip()
                continue
            if cur:
                self.parts[cur] = (self.parts[cur] + " " + line.strip()).strip()
                continue
            mo = RE_OPT.match(line)
            if mo:
                self.options[mo.group(1)] = mo.group(2)
                continue
            if not self.tags:
                self.tags = RE_SRC.findall(line)
            stem_lines.append(RE_SRC.sub("", line))
        self.stem = "\n".join(stem_lines).strip()
        self.norm = norm(self.stem + "".join(self.options.values()))

    @property
    def is_ai(self):
        return any(t.replace(" ", "").startswith("AI自编") for t in self.tags)

    @property
    def retest(self):
        return any(t.startswith("重测") for t in self.tags)

    @property
    def has_calc_or_proof(self):
        if self.kind in ("计算", "证明"):
            return True
        probe = self.stem + "\n" + self.parts.get("步骤", "")
        return bool(RE_CALC_CONTENT.search(probe))

    def text(self):
        return "\n".join([self.head] + self.body)


class Paper:
    def __init__(self, path):
        self.path = Path(path)
        self.short = self.path.stem
        self.raw = read_text(self.path)
        self.meta = {}
        self.questions = []
        self.parse()

    @property
    def kind(self):
        t = self.meta.get("类型", "")
        if "综合" in t:
            return "综合"
        if "专项" in t:
            return "专项"
        return "综合" if "综合" in self.short else "专项"

    @property
    def is_high_risk(self):
        return any(q.has_calc_or_proof for q in self.questions)

    def parse(self):
        section, kind, q = "（无题型标题）", "未知", None
        for line in self.raw.splitlines():
            m = RE_META.match(line)
            if m and not self.questions and q is None:
                self.meta[m.group(1).strip()] = m.group(2).strip()
                continue
            if line.startswith("## "):
                if q:
                    q.finish()
                    q = None
                section = line[3:].strip()
                kind = next((k for key, k in SECTION_KINDS if key in section), "其它")
                continue
            m = RE_Q.match(line)
            if m:
                if q:
                    q.finish()
                q = Q(self, section, kind, m.group(1), m.group(2))
                self.questions.append(q)
                continue
            if q is not None:
                q.body.append(line)
        if q:
            q.finish()


def latex_scan(files):
    """--latex-only：对讲义、A4 纸、资料清单等 Markdown 按段落检查 LaTeX 与截断假链接。"""
    bad, checked = 0, 0
    for f in files:
        raw = read_text(f)
        for u_err in truncated_url_issues(raw):
            print(f"- {Path(f).name}：{u_err}")
            bad += 1
        text = clean_for_math(raw)
        if not RE_MATH.search(text) and "$" not in text:
            print(f"- {Path(f).name}：没有公式，不适用")
            continue
        checked += 1
        lines = raw.splitlines()
        start, buf = 1, []
        fenced = False
        for i, line in enumerate(lines + [""], 1):
            if RE_FENCE.match(line):
                fenced = not fenced
                continue
            if fenced:
                continue
            if line.strip() == "" or line.startswith("#"):
                if buf:
                    for issue in latex_issues("\n".join(buf)):
                        print(f"- {Path(f).name} 第 {start}–{i - 1} 行：{issue}")
                        bad += 1
                buf, start = [], i + 1
            else:
                buf.append(line)
    print(f"\nLaTeX 与链接检查：共 {len(files)} 个文件，其中 {checked} 个含公式，发现 {bad} 处问题")
    if not files:
        print("没有给出任何文件。")
        return 1
    return 1 if bad else 0


def check_workspace_status_sync(papers, ws_root, E, W):
    """跨文件核对 试卷卷首 vs 复核报告.md vs 进度.md 的复核状态一致性。"""
    if not ws_root or not ws_root.exists():
        return
    report_path = ws_root / "复核报告.md"
    prog_path = ws_root / "进度.md"

    if report_path.exists():
        rep_raw = read_text(report_path)
        rep_lines = [
            l for l in rep_raw.splitlines()
            if not re.search(r"通过\s*/\s*不通过|状态\s*[（(]", l)
        ]
        # 检查每份试卷在复核报告中的对应行是否与卷首矛盾
        for p in papers:
            p_status = p.meta.get("复核状态", "").strip()
            p_bucket = primary_status_bucket(p_status)
            mention_lines = [l for l in rep_lines if p.short in l]
            for ml in mention_lines:
                row_hits = classify_status(ml)
                if "未复核" in row_hits and p_bucket not in ("未复核", "未写"):
                    E(f"[状态] 复核报告.md 与 {p.short} 矛盾：报告表格/行仍写「未复核」，但卷首为「{p_status}」")
                elif "不通过" in row_hits and p_bucket not in ("不通过", "未写"):
                    E(f"[状态] 复核报告.md 与 {p.short} 矛盾：报告含「不通过」，但卷首为「{p_status}」")
            # 检查若复核报告声明无独立子代理/同一模型自查，高风险卷却写了「已通过·独立复核」
            if p.is_high_risk and p_bucket == "已通过·独立复核":
                if re.search(r"无法派|派不出|委派.*上限|委派.*耗尽|同一模型自查|降级复核", rep_raw):
                    E(f"[状态] {p.short}：复核报告已说明未能派出独立子代理，卷首不得写「已通过·独立复核」，应改写「自查通过·未经独立复核」")

        # 检查复核报告自身结论行与全文未复核残留
        concl_lines = [l for l in rep_lines if re.search(r"最终结论|^\s*(?:\*\*)?结论(?:\*\*)?\s*[:：]|复核状态", l)]
        concl_hits = classify_status("\n".join(concl_lines))
        if len(concl_hits) > 1:
            E(f"[状态] 复核报告.md：内部复核结论不唯一，同时出现 {'、'.join(concl_hits)}")
        if any("通过" in h and h != "不通过" for h in concl_hits):
            for p in papers:
                if primary_status_bucket(p.meta.get("复核状态", "")) == "未复核":
                    E(f"[状态] {p.short}：复核报告已给出通过类结论，但试卷卷首仍为「未复核」")

    if prog_path.exists():
        prog_raw = read_text(prog_path)
        # 截取「已出试卷与复核状态」小节
        m = re.search(r"^##\s*已出试卷[^\n]*\n(.*?)(?=^##\s|\Z)", prog_raw, re.M | re.S)
        sec_text = m.group(1) if m else ""
        if sec_text.strip():
            for p in papers:
                p_status = p.meta.get("复核状态", "").strip()
                p_bucket = primary_status_bucket(p_status)
                for line in sec_text.splitlines():
                    if p.short in line:
                        l_hits = classify_status(line)
                        if l_hits and p_bucket != "未写" and p_bucket not in l_hits:
                            E(f"[状态] 进度.md 与 {p.short} 卷首复核状态不一致：进度表为 {'/'.join(l_hits)}，卷首为「{p_status}」")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="押题卷与讲义确定性检查")
    ap.add_argument("papers", nargs="+", help="试卷或讲义 Markdown（可用通配符）")
    ap.add_argument("--docx", nargs="*", default=[], help="导出的 docx（可用通配符）")
    ap.add_argument("--workspace", default="", help="工作区根目录（默认自动从 试卷/ 的上一级推断）")
    ap.add_argument("--sim", type=float, default=0.88, help="判重相似度阈值，默认 0.88")
    ap.add_argument("--latex-only", action="store_true",
                    help="只做 LaTeX 与截断链接检查（用于讲义、A4 纸等非试卷文件）")
    a = ap.parse_args()

    files = sorted({f for p in a.papers for f in (glob.glob(p) or [p])})
    if a.latex_only:
        return latex_scan([f for f in files if Path(f).suffix.lower() == ".md"])
    errors, warns, infos = [], [], []
    E, W, I = errors.append, warns.append, infos.append

    papers = []
    for f in files:
        if Path(f).suffix.lower() != ".md":
            continue
        p = Paper(f)
        if not p.questions and NON_PAPER.search(p.short):
            W(f"[目录] {p.short}：不是试卷（没有题目，文件名像报告或计划），已跳过。"
              "试卷/ 目录只放试卷，复核报告和出题计划请放到工作区根目录")
            continue
        papers.append(p)
    if not papers:
        print("没有找到试卷 Markdown 文件。")
        for w in warns:
            print(f"- {w}")
        return 1

    # ---- 单卷状态冲突、风险提示与乱码 ----
    for p in papers:
        status_lines = "\n".join(l for l in p.raw.splitlines() if "复核" in l)
        hit = classify_status(status_lines)
        if len(hit) > 1:
            E(f"[状态] {p.short}：卷内复核状态不唯一，同时出现 {'、'.join(hit)}（R6，A4 第二节）")
        head_status = p.meta.get("复核状态", "").strip()
        head_bucket = primary_status_bucket(head_status)
        if head_bucket == "已通过（未注明是否独立复核）":
            W(f"[状态] {p.short}：卷首写了「{head_status}」，请按 A4 四种固定写法明确标为"
              "「已通过·独立复核（…）」或「自查通过·未经独立复核（…）」")
        if "\ufffd" in p.raw:
            W(f"[乱码] {p.short}：源文件里有替换字符 U+FFFD")
        for u_err in truncated_url_issues(p.raw):
            E(f"[链接] {p.short}：{u_err}")
        if not p.questions:
            E(f"[题量] {p.short}：没有解析到任何题目（检查是否用了 `### 1. 题干` 格式）——空卷不允许")

    # ---- 跨文件复核状态同步检查 ----
    ws_root = Path(a.workspace).resolve() if a.workspace else (
        papers[0].path.resolve().parent.parent
        if papers[0].path.resolve().parent.name == "试卷"
        else papers[0].path.resolve().parent
    )
    check_workspace_status_sync(papers, ws_root, E, W)

    allq = [q for p in papers for q in p.questions]

    # ---- 7 解析完整性 / 来源标记 / R3 / LaTeX ----
    for q in allq:
        miss = [k for k in PARTS if not q.parts.get(k)]
        if miss:
            E(f"[解析] {q.label}：缺 {'、'.join(miss)}")
        if not q.tags:
            E(f"[来源] {q.label}：没有来源标记（【来源：…】/【AI 自编·…】/【重测：…】）")
        if q.kind == "计算" and q.is_ai:
            E(f"[R3] {q.label}：计算题标了 AI 自编——计算题只能用资料原题")
        for issue in latex_issues(q.text()):
            E(f"[LaTeX] {q.label}：{issue}")

    # ---- 8 选择题 ----
    for p in papers:
        single = [q for q in p.questions if q.kind == "单选"]
        for q in [q for q in p.questions if q.kind in ("单选", "多选")]:
            if len(q.options) < 2:
                E(f"[选择] {q.label}：选项少于 2 个（选项需写成 `A. …` 独占一行）")
                continue
            ans = re.sub(r"[^A-H]", "", q.parts.get("答案", "").upper())
            if not ans or any(c not in q.options for c in ans):
                E(f"[选择] {q.label}：答案「{q.parts.get('答案', '')}」不在选项里")
            lens = {k: len(v) for k, v in q.options.items()}
            lo, hi = min(lens.values()), max(lens.values())
            if hi >= 2 * max(lo, 1) and hi - lo >= 6:
                W(f"[选择] {q.label}：选项长短差异大（最短 {lo} 字，最长 {hi} 字），非原题时注意避免泄题")
        letters, longest_hits = [], 0
        for q in single:
            ans = re.sub(r"[^A-H]", "", q.parts.get("答案", "").upper())[:1]
            if not ans or not q.options:
                continue
            letters.append(ans)
            lens = {k: len(v) for k, v in q.options.items()}
            mx = max(lens.values())
            if lens.get(ans) == mx and list(lens.values()).count(mx) == 1:
                longest_hits += 1
        n = len(letters)
        if n >= 4:
            c = Counter(letters)
            top, cnt = c.most_common(1)[0]
            if cnt / n > 0.5:
                W(f"[选择] {p.short}：单选答案 {cnt}/{n} 都是 {top}，位置分布不均")
            run, best = 1, 1
            for x, y in zip(letters, letters[1:]):
                run = run + 1 if x == y else 1
                best = max(best, run)
            if best >= 4:
                W(f"[选择] {p.short}：有连续 {best} 道单选答案相同")
            if longest_hits / n > 0.6:
                W(f"[选择] {p.short}：{longest_hits}/{n} 道单选的正确项是唯一最长的选项，可能泄题")
            I(f"[选择] {p.short}：单选答案分布 {dict(sorted(c.items()))}")

    # ---- 5 去重 & 新题占比（A3 算账硬约束） ----
    for i, q1 in enumerate(allq):
        if len(q1.norm) < 8:
            continue
        for q2 in allq[i + 1:]:
            if len(q2.norm) < 8:
                continue
            sm = difflib.SequenceMatcher(None, q1.norm, q2.norm)
            if sm.real_quick_ratio() < a.sim or sm.quick_ratio() < a.sim:
                continue
            r = sm.ratio()
            if r < a.sim:
                continue
            pair = f"{q1.label} ≈ {q2.label}（相似度 {r:.2f}）"
            k1, k2 = q1.paper.kind, q2.paper.kind
            if q1.paper is q2.paper:
                E(f"[去重] 卷内重复：{pair}")
            elif k1 == k2:
                E(f"[去重] 两套{k1}卷之间重复：{pair}")
            else:
                zh = q1 if k1 == "综合" else q2
                if zh.retest:
                    I(f"[去重] 已标重测：{pair}")
                else:
                    E(f"[去重] 综合卷与专项卷重复但未标【重测】：{pair}")

    # 检查综合卷是否新独立题少于一半（当同时存在专项卷时）
    has_special = any(p.kind == "专项" for p in papers)
    if has_special:
        for p in [x for x in papers if x.kind == "综合" and x.questions]:
            retest_cnt = sum(q.retest for q in p.questions)
            new_cnt = len(p.questions) - retest_cnt
            if new_cnt * 2 < len(p.questions):
                E(f"[题量] {p.short}：共 {len(p.questions)} 题，其中重测 {retest_cnt} 题、独立新题仅 {new_cnt} 题（不足一半）。"
                  "按 A3/A5 算账规则，真题少时不应拆专项+综合凑套，应合并为 1 套综合卷")

    # ---- 6 题型、数量与风险定级 ----
    print("# 押题卷机械检查报告\n")
    print("| 试卷 | 类型 | 风险定级 | 复核状态（卷首） | 题型与题量 | AI 自编 / 重测 |")
    print("|---|---|---|---|---|---|")
    for p in papers:
        c = Counter(q.section for q in p.questions)
        dist = "；".join(f"{s} {n}" for s, n in c.items()) or "无"
        ai = sum(q.is_ai for q in p.questions)
        rt = sum(q.retest for q in p.questions)
        risk = "高风险（含计算/推导）" if p.is_high_risk else "低风险（纯概念）"
        print(f"| {p.short} | {p.kind} | {risk} | {p.meta.get('复核状态', '未写')} | {dist} | 自编 {ai} / 重测 {rt} |")
    print("\n注：高风险卷须派独立子代理复核；若环境无法派子代理，状态只能写「自查通过·未经独立复核」，不得写「已通过·独立复核」。\n")

    # ---- docx ----
    dfiles = sorted({f for p in a.docx for f in (glob.glob(p) or [p])})
    if dfiles:
        try:
            import docx  # python-docx
        except ImportError:
            W("[导出] 未安装 python-docx，跳过 docx 检查（pip install python-docx）")
            dfiles = []
    by_stem = {p.short: p for p in papers}
    for f in dfiles:
        d = docx.Document(f)
        texts = [para.text for para in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                texts.extend(cell.text for cell in row.cells)
        full = "\n".join(texts)
        stem = Path(f).stem
        if "\ufffd" in full or "\u25a1" in full:
            E(f"[导出] {stem}.docx：含乱码或缺字方框（导出视觉缺陷，R6）")
        if "$" in full:
            W(f"[导出] {stem}.docx：正文里仍有 `$`，公式可能没有转换成 Word 公式")
        p = by_stem.get(stem)
        if p:
            nfull = norm(full)
            keyed = [(q, stem_key(q.head)) for q in p.questions]
            lost = [q for q, k in keyed if len(k) >= 4 and k not in nfull]
            if lost:
                E(f"[导出] {stem}.docx：有 {len(lost)} 道题在 docx 里找不到题干开头，例如 {lost[0].label}")
            else:
                I(f"[导出] {stem}.docx：{len(p.questions)} 道题的题干都能在 docx 中找到")
        else:
            W(f"[导出] {stem}.docx：找不到同名的 .md 源文件，只做了乱码检查")

    def dump(title, items):
        print(f"## {title}（{len(items)}）")
        for x in items:
            print(f"- {x}")
        print()

    dump("错误", errors)
    dump("警告", warns)
    dump("信息", infos)

    print("## 对应 A4 复核清单")
    print("| # | 检查项 | 脚本结论 |")
    print("|---|---|---|")

    def verdict(tag):
        e = [x for x in errors if x.startswith(tag)]
        w = [x for x in warns if x.startswith(tag)]
        return "不通过" if e else ("有警告，需人工确认" if w else "机械项通过")

    rows = [
        ("1", "答案正确性", "未检查（高风险卷须独立子代理重算，不可用时倒序自查并降级标注）"),
        ("2", "LaTeX 与版面", verdict("[LaTeX]") + "；版面视觉需最终交付前核验一次" + ("" if dfiles else "；未提供 docx")),
        ("3", "公式字符一致性", "未检查（需对照资料）"),
        ("4", "图像一致性", "未检查（需对照原图）"),
        ("5", "去重", verdict("[去重]")),
        ("6", "题型与数量", ("不通过（新题不足一半或空卷）" if any("[题量]" in x for x in errors) else "统计见上表，需与出题计划对照")),
        ("7", "解析完整性", verdict("[解析]")),
        ("8", "选择题细节", verdict("[选择]") if any(q.kind in ("单选", "多选") for q in allq) else "不适用"),
    ]
    for r in rows:
        print(f"| {r[0]} | {r[1]} | {r[2]} |")
    print("\n另：来源标记 → " + verdict("[来源]") + "；计算题来源（R3）→ " + verdict("[R3]")
          + "；跨文件复核状态 → " + verdict("[状态]") + "；链接完整性 → " + verdict("[链接]"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
