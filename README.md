<p align="center">
  <img src="assets/hero-banner.jpg" alt="tuji-learn - AI Learning Pathfinder" width="100%" />
</p>

<h1 align="center">突击学习 · 学习引路人 (<code>tuji-learn</code>)</h1>

<p align="center">
  <img src="https://img.shields.io/badge/Version-v5.3-0ea5e9?style=flat-square" alt="Version v5.3" />
  <img src="https://img.shields.io/badge/License-MIT-22c55e?style=flat-square" alt="License MIT" />
  <img src="https://img.shields.io/badge/Eval_Pass_Rate-100%25_(51%2F51)-f59e0b?style=flat-square" alt="Eval 51/51" />
  <img src="https://img.shields.io/badge/Python-3.8%2B-3b82f6?style=flat-square" alt="Python 3.8+" />
</p>

> **不只是期末突击，更是一套给 AI 用的「学习教练 + 引路人」技能（Agent Skill）。**
>
> 从终点的真实约束出发，倒推最小必学集；不编造资料、不假装你学会了、关键检查交给 Python 脚本，把学习进度存进可跨会话续接的轻量工作区。

**当前版本：v5.3**（2026-12-05）｜ 适用平台：Antigravity / Claude Code / Codex / OpenClaw / 任何支持自定义指令或本地文件的 AI 助手

---

## 为什么做这个项目？

用普通 AI 学东西，最容易踩四个坑：
1. **一本正经地胡说八道**：编造教材页码、推荐不存在的书和链接、自编物理上不成立的计算题数值。
2. **「我讲完了」=「你学会了」**：一口气输出几千字讲义，不检验复述、不跑代码、不区分「原题」和「AI 自编」。
3. **学前置知识直接劝退**：想入坑穿越机被拖进一整本《电路》，想学《自动控制原理》被拖进整本《复变函数》。
4. **跨会话失忆**：换个新对话就忘掉你学到哪、错在哪、用什么软件版本。

`tuji-learn` 用 **「硬规则 + 按需加载流程 + 确定性 Python 脚本 + 学习工作区」** 解决这四个问题。

---

## 核心能力：三条主路径 + 两套随插机制

<p align="center">
  <img src="assets/architecture-flow.jpg" alt="tuji-learn 系统架构：目标引路层 × 确定性执行引擎" width="100%" />
</p>

| 路径 / 机制 | 适合什么场景 | 怎么带你走 | 核心产出 |
|---|---|---|---|
| **A · 应试突击** | 期末考、考研专业课、等级考（支持 **急救<48h / 标准 / 充裕** 三档） | 材料核对 → 资料地图 → 按课件 6 步讲 → 真题优先出卷 → **强制复核** → 综合卷与两栏 A4 纸 → 批改查漏 | 押题卷（`.md` + 原生公式 `.docx`）、复核报告、考前两栏 A4 纸、错题与薄弱点清单 |
| **B · 领域学习** | 系统掌握一门课或单一技术栈（如零基础学 Python 数据分析） | 目标诊断 → 盘点/搜集资料 → 范围清单 → 依赖路径表 → 分段开课与实跑练习 | 学习任务书、资料清单（含核实状态与日期）、学习范围与路径表、讲义与实跑源文件 |
| **G · 目标引路** | 跨领域项目、科研入门、竞赛备赛（入坑穿越机、3D 建模、进组复现论文、周培源/物理竞赛/挑战杯/国创赛） | 目标具体化 → **领域/赛事地图** → 倒推能力树（标明「够用深度」）→ 诊断跳过已会 → 里程碑路线 → 执行与复盘 | 领域地图/赛事档案、能力树、里程碑路线、多引擎任务卡与讲义 |
| **补洞 / 定向前置包** | 讲课中途卡住概念（**即时小洞**），或**学 A 前专门速补先修课 B**（如学自控前只补复变最核心的 30%） | 倒推裁剪表（**先写明砍掉不学什么**）→ 2–4 题探底跳过已会 → 1–4 课速补 → **拿主任务真题桥接验收** | 前置裁剪表、短课讲义、桥接验收记录 |
| **实操引擎** | 编程、CAD/仿真软件、焊接组装、申报书与答辩 | 任务卡 → **安全与成本门槛**（锂电/烙铁/拆桨/空域法规核实）→ 先模拟后实物 → 故障排查训练 | 可复现任务卡、真实运行输出、排查记录 |

---

## 杀手锏：第一性原理「定向前置裁剪」

传统自学最容易半途而废的原因，是被迫从头啃完一整本先修教材。`tuji-learn` 从你的目标任务反向裁剪，**先明确写清砍掉哪些不学**，只补最核心的 30%，最后直接拿主任务的真实题目桥接验收：

<p align="center">
  <img src="assets/prerequisite-pruning.jpg" alt="第一性原理：学自控原理前如何定向补复变函数" width="100%" />
</p>

---

## 它凭什么比「直接问 AI」更可靠？

<p align="center">
  <img src="assets/benchmark-guardrails.jpg" alt="真实离线评测与四大防翻车护栏" width="100%" />
</p>

- **四档证据标记（R2）**：严格区分 `【原文】`（须在源文件搜到连续 ≥8 字原句）、`【释义】`、`【待核验】`、`【AI 自编】`；计算题**只用资料原题数据**（R3），插图**只用原图**（R4）。
- **学会要有可见证据（R7）**：只有学习者复述或实操输出才记「通过 / 部分通过 / 未通过 / 待答」；口头说「写对了」不贴输出一律记「待答」。
- **第一性原理 6 步讲解法**：定目标 → 搭主干 → 拆到底层 → 对照源头 → 极限/实验检验 → 讲出来验算（针对推导计算 / 记忆论述 / 操作技能三种学科自动切换）。
- **确定性 Python 脚本护栏（`scripts/`）**：
  - `init_workspace.py`：一键建立 A/B/G 轻量工作区（支持 `--here` 就地初始化与 `--file` 按需补建，不预建空文件）。
  - `check_paper.py`：自动检查试卷四件套、来源标记、跨卷去重、选择题分布泄题、LaTeX 公式配对与空分母、截断假链接、算式风险自动定级，以及**跨文件复核状态一致性**（`试卷/*.md` 卷首 vs `复核报告.md` vs `进度.md`）。
  - `export_docx.py`：优先调用 `pandoc` 将 LaTeX 转为原生 Word 公式（支持 `--a4-two-column` 窄边距两栏 A4），并自动校验乱码与漏题。

---

## 评测表现（真实离线对比）

- **Iteration 1**（5 场景对照评测：高数期末、零基础 Python、文科背诵、入坑穿越机、周培源力学竞赛）：
  - **使用本技能**：**51 / 51 (100%)** 严格通过硬规则守门；
  - **不使用技能**：**15 / 51 (29.4%)**（集中暴露无来源编造计算题、编造考频与赛期、缺证据标记、讲完即当学会）。
- **Iteration 2 & v5.3 回归**：覆盖跨会话断点续接（`resume-partial`）与教材/课件符号冲突（`gaoshu-final`），修复了跨文件复核状态同步、综合卷新题占比算术门禁与 `$` 价格误报；历史样本回归测试全部通过。

---

## 快速开始

### 方式一：作为 Agent Skill 安装（推荐）
将本仓库目录放入你的 Agent 技能目录（例如 `~/.dsh/skills/tuji-learn/` 或 `~/.agents/skills/tuji-learn/`）。对话时直接说出你的目标即可触发：
- 「下周三高数期末，这是课件和往年题，带我突击并出押题卷」
- 「我零基础想学 Python 做数据分析，每周 5 小时」
- 「我想学自动控制原理，但复变函数没学过，先帮我补够用的前置」
- 「我想入坑穿越机，预算 2000 左右，电路和代码都不会」

### 方式二：运行辅助脚本（可选）
环境依赖：Python 3.8+、`python-docx`（`pip install python-docx`）；推荐安装 `pandoc` 以获得原生 Word 公式。

```bash
# 初始化工作区（支持 A / B / G）
python scripts/init_workspace.py --mode G --name "穿越机入坑" --dir ./study

# 检查试卷与跨文件复核状态
python scripts/check_paper.py 试卷/*.md --docx 试卷/*.docx --workspace .

# 导出两栏 A4 考前纸 Word
python scripts/export_docx.py A4纸.md --a4-two-column
```

---

## 目录结构

```text
SKILL.md                 入口路由与核心执行契约
references/核心/          硬规则（R1–R11）、讲解法、工作区、补洞（即时小洞＋定向前置包）
references/A-应试突击/    A0–A6
references/B-领域学习/    B0–B5
references/G-目标引路/    G0–G4
references/C-实操/        实操引擎
references/S-路径切换.md
scripts/                 init_workspace.py、check_paper.py、export_docx.py
docs/                    版本修订说明与 v4.1 人用归档版（运行时不读）
```

## 已知局限

已通过多场景离线对照评测与脚本历史样本回归验证，但**尚未跟完一门完整的真实学期课程或长周期赛事**；`docs/v4.1-人用版/` 为早期网页复制粘贴归档版，未同步至 v5。

## 许可与致谢

MIT License © 2026 ljyhavefun-ai。学习工作区、「讲过不等于学会」等设计参考了 Matt Pocock 的 [teach](https://github.com/mattpocock/skills/tree/main/skills/productivity/teach)（MIT）。
