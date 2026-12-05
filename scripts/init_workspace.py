#!/usr/bin/env python3
"""创建学习工作区（路径 A / B / G）。不会覆盖已有文件，可重复运行用于补齐。

用法：
  python init_workspace.py --mode A --name "高等数学A" --dir D:/学习
  python init_workspace.py --mode G --name "穿越机入坑" --dir ./outputs --here
  python init_workspace.py --mode B --name "Python数据分析" --here --file 学习范围与路径.md

默认只建当前阶段马上要用的核心文件；学习范围与路径、术语表、错题与薄弱点等
在用到时再用 --file 或直接按模板创建，避免一开始堆空文件。

目录规则：
- 默认工作区目录 = <dir>/<name>
- 加 --here 时，直接把 <dir> 当作工作区根目录（适合已在指定目录内操作，不再多套一层子目录）
"""
import argparse
import datetime
import sys
from pathlib import Path

TODAY = datetime.date.today().isoformat()

T = {
    "进度.md": """# {name} 突击进度
建立日期：{today}
考试时间：待填    时间档位：急救 / 标准 / 充裕（待定）
学习形式：纸笔作答＋Markdown 讲义（默认，可随时改）

## 阶段状态
| 阶段 | 状态 | 产出文件 | 备注 |
|---|---|---|---|
| A0 材料核对 | 未开始 | | |
| A1 资料地图 | 未开始 | | |
| A2 讲解 | 未开始 | | |
| A3 出卷 | 未开始 | | |
| A4 复核 | 未开始 | | |
| A5 综合卷与 A4 纸 | 未开始 | | |
| A6 批改查漏 | 未开始 | | |

## 已讲章节与回忆题结果

## 已出试卷与复核状态（须与卷首及 复核报告.md 一字不差）

## 本次未覆盖

## 下次从哪里继续

## 审计日志（内部留痕，不放进回复与讲义）
""",
    "错题与薄弱点.md": """# {name} 错题与薄弱点
| 日期 | 卷/题号 | 考点 | 错因 | 补救动作 | 重测结果 |
|---|---|---|---|---|---|
""",
    "学习任务书.md": """# 学习任务书：{name}
建立日期：{today}

## 目标（一句话）

## 为什么学

## 成功标准（2–4 条，可检验）

## 约束（时间、设备、预算、偏好）

## 不学什么

## 更新记录
| 日期 | 改了什么 | 为什么 |
|---|---|---|
""",
    "资料清单.md": """# {name} 资料清单

## 知识来源

## 社群 / 实践场所（可选）

## 缺口
""",
    "学习范围与路径.md": """# {name} 学习范围与路径

## 一、学习范围清单（B3）
| 主题 | 子主题 | 对应目标 | 证据来源 | 掌握深度 | 前置 | 存疑或冲突 |
|---|---|---|---|---|---|---|

## 二、明确不学什么

## 三、学习路径表（B4）
| 段 | 主题 | 掌握深度 | 输入资料 | 学习动作 | 学习形式 | 本段输出 | 检验方式 | 参考用时 | 状态 |
|---|---|---|---|---|---|---|---|---|---|

## 四、时间不够时的取舍
- 先保：
- 可砍（不砍检验环节）：

## 审计日志（内部留痕，不放进回复与讲义）
""",
    "术语表.md": """# {name} 术语表
（只收学习者已经验证能正确使用的词）

""",
    "偏好与备忘.md": """# 偏好与备忘
- 学习形式：按内容默认（可随时改）
- 操作系统与常用工具：待确认

## 待确认问题（唯一登记处，就地更新：未问 / 已问待答 / 已确认，不重复列两节）
""",
    "能力树.md": """# 能力树：{name}

## 里程碑

## 节点
（格式：- [主线/支线/可延后] 节点名 — 类型 — 够用深度 — 状态 — 服务里程碑）

## 关键路径

## 诊断记录
| 日期 | 节点 | 题目 | 结果 |
|---|---|---|---|
""",
    "里程碑.md": """# 里程碑：{name}
| # | 里程碑（可观察的成果） | 需要的节点 | 证据 | 参考时间范围 | 状态 |
|---|---|---|---|---|---|

## 路线
| 段 | 节点 | 引擎 | 本段输出 | 检验方式 | 学习形式 |
|---|---|---|---|---|---|

## 时间不够时
先保：
可砍：
""",
    "领域地图.md": """# 领域地图：{name}
（事实信息逐条写核实日期；核不到标【待核验】）

## 这个领域在做什么
## 新手典型路线
## 入门成本
## 常见坑与放弃点
## 安全与法规
## 社群与求助渠道
## 入门术语
""",
}

MODES = {
    "A": ["进度.md"],
    "B": ["学习任务书.md", "资料清单.md", "偏好与备忘.md"],
    "G": ["学习任务书.md", "资料清单.md", "偏好与备忘.md",
          "能力树.md", "里程碑.md", "领域地图.md"],
}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="创建学习工作区")
    p.add_argument("--mode", required=True, choices=["A", "B", "G"])
    p.add_argument("--name", default="", help="科目或目标名（默认用作子目录名；加 --here 时仅用于填充标题）")
    p.add_argument("--dir", default=".", help="父目录（加 --here 时即为工作区根目录），默认当前目录")
    p.add_argument("--here", action="store_true",
                   help="直接在 --dir 目录内初始化文件，不再新建 <name> 子目录")
    p.add_argument("--file", action="append", default=[],
                   help=f"按需补建某个模板文件，可重复；可选：{'、'.join(T)}")
    a = p.parse_args()

    base = Path(a.dir).expanduser().resolve()
    name = a.name.strip() or (base.name if a.here else "")
    if not name:
        print("请提供 --name，或配合 --here 使用当前目录名。")
        return 2

    bad = set('<>:"/\\|?*')
    if not a.here and any(c in bad for c in name):
        print(f"作为目录名时，--name 不能含这些字符：{''.join(sorted(bad))}")
        return 2

    root = base if a.here else (base / name)
    root.mkdir(parents=True, exist_ok=True)

    created, kept = [], []
    unknown = [f for f in a.file if f not in T]
    if unknown:
        print(f"没有这些模板：{'、'.join(unknown)}；可选：{'、'.join(T)}")
        return 2
    for f in (a.file or MODES[a.mode]):
        path = root / f
        if path.exists():
            kept.append(f)
            continue
        path.write_text(T[f].format(name=name, today=TODAY), encoding="utf-8")
        created.append(f)

    print(f"工作区：{root}")
    print(f"新建：{', '.join(created) or '无'}")
    if kept:
        print(f"已存在、未改动：{', '.join(kept)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
