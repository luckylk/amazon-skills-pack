# -*- coding: utf-8 -*-
"""对照 html_report_contract.yaml 检查各阶段 HTML 是否达标

用法：
    python 检查HTML达标.py                    # 检查默认 run
    python 检查HTML达标.py <run目录>          # 指定 run
"""
import io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RUN = os.path.join(HERE, "salon_runs", "2026-07-28_pet_supplies_salon")

# 契约下限（与 templates/html_report_contract.yaml 保持一致）
SPEC = [
    ("S1 综合可行性", "生成报告/HTML/阶段_S1_选品可行性研究报告.html",
     {"size_kb": 70, "section": 30, "table": 24, "svg": 3, "kpi": 5, "bar": 5},
     {"size_kb": 92, "section": 38, "table": 31, "svg": 3, "kpi": 7, "bar": 7}),
    ("S2 词库·SIF", "生成报告/HTML/06_SIF_产品词库.html",
     {"size_kb": 300, "section": 12, "kpi": 16, "bar": 8, "svg": 3, "table": 12, "details": 5},
     {"size_kb": 421, "section": 14, "kpi": 21, "bar": 10, "svg": 3, "table": 15, "details": 2}),
    ("S2 词库·卖家精灵", "生成报告/HTML/06_卖家精灵_产品词库.html",
     {"size_kb": 300, "section": 12, "kpi": 16, "bar": 8, "svg": 3, "table": 12, "details": 5}, {}),
    ("S2 词库·西柚", "生成报告/HTML/06_西柚_产品词库.html",
     {"section": 12, "kpi": 16, "bar": 8, "svg": 3, "table": 12, "details": 5}, {}),
    ("S2 三源差异对照", "生成报告/HTML/06C_三源差异对照.html",
     {"size_kb": 100, "section": 12, "kpi": 10, "svg": 3, "table": 10, "details": 3}, {}),
    ("S2 Listing文案", "生成报告/HTML/07_Listing文案.html",
     {"size_kb": 40, "section": 12, "bar": 24, "table": 16, "details": 3},
     {"size_kb": 51, "section": 15, "bar": 30, "table": 20, "details": 3}),
    ("S3 视觉方案", "生成报告/HTML/阶段_S3_视觉方案.html",
     {"size_kb": 60, "section": 15, "table": 10, "details": 3}, {}),
    ("S4 广告架构", "生成报告/HTML/阶段_S4_广告架构.html",
     {"size_kb": 50, "section": 12, "table": 12, "bar": 8}, {}),
]

PAT = {
    "section": r"<section",
    "table":   r"<table",
    "svg":     r"<svg",
    "details": r"<details",
    "kpi":     r'class="kpi|stat-card',
    "bar":     r"barrow|bar-fill|barfill",
}


def measure(path):
    s = io.open(path, encoding="utf-8", errors="ignore").read()
    m = {"size_kb": os.path.getsize(path) // 1024}
    for k, p in PAT.items():
        m[k] = len(re.findall(p, s))
    return m


def main():
    run = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_RUN
    if not os.path.isdir(run):
        print(f"找不到 run 目录：{run}")
        return 1

    print(f"\nrun: {run}\n")
    allpass = True

    for name, rel, mini, base in SPEC:
        p = os.path.join(run, rel.replace("/", os.sep))
        if not os.path.exists(p):
            print(f"  {name:16} —— 未生成\n")
            continue

        got = measure(p)
        bad = [k for k in mini if got.get(k, 0) < mini[k]]
        flag = "PASS" if not bad else "FAIL"
        if bad:
            allpass = False

        print(f"  {name:16} [{flag}]")
        head = "    {:<10}{:>8}{:>8}{:>10}".format("指标", "实测", "下限", "07-26基准")
        print(head)
        for k in mini:
            mark = "  <<<" if k in bad else ""
            print("    {:<10}{:>8}{:>8}{:>10}{}".format(
                k, got.get(k, 0), mini[k], base.get(k, "-"), mark))
        print()

    print("=" * 46)
    print("全部达标" if allpass else "存在未达标项 —— 换干净窗口重出 HTML")
    print("=" * 46)
    return 0 if allpass else 1


if __name__ == "__main__":
    sys.exit(main())
