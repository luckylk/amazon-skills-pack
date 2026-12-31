#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
产物契约校验器 —— 对照 templates/artifact_contract.md 检查一个 run 目录。

契约是权威的，实跑必须服从。这个脚本把「感觉不统一」变成一张能勾掉的清单。

用法:
    python 校验产物契约.py <run目录>
    python 校验产物契约.py <run目录> --path supply-first   # 手动指定路径，不靠自动判定
    python 校验产物契约.py <run目录> --json                # 机器可读，给闸门用
    python 校验产物契约.py <run目录> --contract <artifact_contract.md>

退出码（阶段闸门按这个判）:
    0 = 合规，放行
    1 = 存在分叉 / 版本并存 / 顶层目录违规 —— ⛔ 拦截，必须修
    2 = 仅有缺失 —— ⚠️ 报给主讲，人工判是不是这条路径本来就不跑
    3 = 参数或环境错误
"""

import argparse
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------- 契约常量

# 顶层目录唯一真相表。⛔ 不在表内的一律不许建。
ALLOWED_TOP_DIRS = {
    "生成报告": "点报告、YAML 中间件、阶段报告",
    "产品资料": "1688 原始媒体",
    "产品垫图": "筛选复制重编号后的出图参考资产",
    "关键词导出": "三来源原始导出",
    "visuals": "主副图成品",
    "aplus_visuals": "A+ 成品",
    "video_exports": "视频成片",
    "视频垫图": "视频垫图与关键帧",
    "bulk": "Bulk 表与上传说明",
    "运行数据": "过程脚本、临时 JSON、渲染器",
    "运行输入": "用户回填的原始输入",
}

# 已知的错误顶层目录 → 应该去哪
KNOWN_BAD_TOP_DIRS = {
    "HTML": "生成报告/HTML/（HTML 只有一个家）",
    "生成图片": "主副图→visuals/，A+→aplus_visuals/（不许合成一个再分子目录）",
    "视频总包": "video_exports/（打包是发放动作，不是 run 产物）",
    "产品视频": "video_exports/ + 生成报告/14*（分镜等点报告归生成报告）",
    "供应商资料": "产品资料/ 或 运行输入/（视是原始媒体还是用户回填）",
    "图片总包": "打包是发放动作，不进 run 产物",
}

# step 分档：required / path:xxx / optional
STEP_TIERS = {
    # 两条路径都必须有
    "single_point_intake": "required_if_singlepoint",
    "market_research": "required",
    "ip_compliance": "required",
    "phase_s1": "required",
    "competitor_asin_research": "required",
    "keyword_export_prepare": "required",
    "keyword_research": "required",
    "keyword_html_report": "required",
    "listing_copy": "required",
    "phase_s2": "required",
    "stage_acceptance": "required",
    # 仅 condition-first
    "intake_interview": "path:condition-first",
    "condition_select": "path:condition-first",
    # 仅 supply-first
    "enterprise_data_ingest": "path:supply-first",
    "data_intake": "path:supply-first",
    "supplier": "path:supply-first",
    "supplier_data_request": "path:supply-first",
    "supplier_data_merge": "path:supply-first",
    "product_scrape": "path:supply-first",
    # 跑到了才要（由实跑产物反推，见 conditional_required）
    "visual_learn": "conditional:visual",
    "visual_asset_prepare": "conditional:visual",
    "image_design": "conditional:visual",
    "visual_generation_ready": "conditional:visual",
    "visual_generation": "conditional:visual",
    "premium_aplus": "conditional:visual",
    "phase_s3": "conditional:visual",
    "ad_intake": "conditional:ad",
    "ad_architecture": "conditional:ad",
    "bulk": "conditional:ad",
    "phase_s4": "conditional:ad",
    # 按需触发，缺了静默
    "standard_aplus": "optional",
    "ad_diagnosis": "optional",
    "ad_upload_support": "optional",
    "product_video": "optional",
    "video_asset_prepare": "optional",
    "video_generation_ready": "optional",
    "video_production": "optional",
    "phase_s5": "optional",
    "html_report": "optional",
}

# 条件档的触发探针：这些文件存在，说明该阶段跑过了，对应产物就成为必需
CONDITIONAL_PROBES = {
    "visual": ["生成报告/08_主副图设计方案.md", "生成报告/visual_playbook.yaml"],
    "ad": ["生成报告/ad_plan.yaml", "生成报告/11_新品广告架构.md"],
}

PLACEHOLDERS = {
    "{商品ID}": r"[^/\\]+",
    "{date}": r"\d{6,8}",
    "{n}": r"\d+",
    "{report_slug}": r"[^/\\]+",
    "{产品简称}": r"[^/\\]+",
    "{日期}": r"\d{6,8}",
}

# 契约承认的合法后缀（补丁三）：可选日期 + demo 标记，都是口令明确要求的
#   bulk/Bulk上传说明[_{date}][_DEMO_ONLY_NOT_UPLOADABLE].md
LEGIT_SUFFIX_RE = r"(_\d{6,8})?(_DEMO_ONLY_NOT_UPLOADABLE)?"

# 允许的分源 source key（补丁二）：只许小写英文
ALLOWED_SOURCE_KEYS = {"sif", "sellersprite", "xiyou"}

# 不进契约但允许存在的过程文件
COMMON_WHITELIST = [
    r"^workflow_state\.yaml$",
    r"^_NEXT_.+\.md$",
    r"^_PLAN_.+\.md$",
    r".*\.bak(-[\w-]+)?$",
    r".*\.log$",
    r"^生成报告/.*_data_source_log.*\.yaml$",
    r"^生成报告/分源明细/",
    r"^关键词导出/",
    r"^产品资料/",
    r"^产品垫图/",
    r"^视频垫图/",
    r"^visuals/",
    r"^aplus_visuals/",
    r"^video_exports/",
    r"^运行数据/",
    r"^运行输入/",
    r"^fx_rate_snapshot\.yaml$",
]

# 版本并存只查报告类产物。visuals/ 下的 _v1/_v2 是出图迭代，属设计如此。
VERSIONED_SCOPE = ("生成报告/", "bulk/")


# ---------------------------------------------------------------- 契约解析


def parse_contract(contract_path: Path):
    """从 artifact_contract.md 解析 step_id → [canonical 路径]。"""
    text = contract_path.read_text(encoding="utf-8")
    steps, in_table = {}, False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("| step_id"):
            in_table = True
            continue
        if not in_table:
            continue
        if not line.startswith("|"):
            break
        if set(line) <= set("|- "):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) < 2:
            continue
        step_id, raw = cols[0], cols[1]
        paths = re.findall(r"`([^`]+)`", raw)
        if not paths:
            if "→" in raw:
                raw = raw.split("→", 1)[1]
            paths = [
                p.strip() for p in raw.split("、")
                if ("/" in p or "." in p) and "或" not in p
            ]
        paths = [p.strip() for p in paths if p.strip()]
        if paths:
            steps[step_id] = paths
    return steps


def path_to_regex(canonical: str) -> re.Pattern:
    pat = canonical
    for ph, rx in PLACEHOLDERS.items():
        pat = pat.replace(ph, "\x00" + rx + "\x00")
    parts = pat.split("\x00")
    escaped = "".join(p if i % 2 else re.escape(p) for i, p in enumerate(parts))
    if canonical.endswith("/"):
        return re.compile("^" + escaped)
    stem, dot, ext = escaped.rpartition(re.escape("."))
    if dot:
        escaped = stem + LEGIT_SUFFIX_RE + dot + ext
    return re.compile("^" + escaped + "$")


def fork_pattern(canonical: str) -> re.Pattern:
    """同物异名 / 分叉探测：同目录、同主干、带额外尾巴的文件。"""
    p = canonical.rstrip("/")
    parent = str(Path(p).parent).replace("\\", "/")
    stem, ext = Path(p).stem, Path(p).suffix
    prefix = "" if parent in (".", "") else re.escape(parent) + "/"
    ext_esc = re.escape(ext) if ext else r"\.[^.]+"
    return re.compile("^" + prefix + re.escape(stem) + r"[^/]*" + ext_esc + "$")


# ---------------------------------------------------------------- 扫描与判定


def detect_path(files, run_dir: Path) -> str:
    """判定这个 run 走的是 condition-first 还是 supply-first。"""
    ws = run_dir / "workflow_state.yaml"
    if ws.is_file():
        try:
            text = ws.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"supply[_-]?first", text, re.I):
                return "supply-first"
            if re.search(r"condition[_-]?first", text, re.I):
                return "condition-first"
        except OSError:
            pass
    fs = set(files)
    supply_markers = {
        "生成报告/enterprise_data_manifest.yaml",
        "生成报告/00C_资料接入与优化建议报告.md",
    }
    if fs & supply_markers:
        return "supply-first"
    if "生成报告/00A_选品需求确认单.md" in fs:
        return "condition-first"
    return "unknown"


def tier_active(step_id: str, run_path: str, files) -> bool:
    """这个 step 在本 run 里算不算必需。"""
    tier = STEP_TIERS.get(step_id, "required")
    if tier == "required":
        return True
    if tier == "optional":
        return False
    if tier == "required_if_singlepoint":
        return "生成报告/00B_单点任务接入单.md" in files
    if tier.startswith("path:"):
        want = tier.split(":", 1)[1]
        return run_path in (want, "unknown")
    if tier.startswith("conditional:"):
        key = tier.split(":", 1)[1]
        fs = set(files)
        return bool(fs & set(CONDITIONAL_PROBES.get(key, [])))
    return True


def whitelisted(rel: str) -> bool:
    return any(re.search(rx, rel) for rx in COMMON_WHITELIST)


def check_top_dirs(run_dir: Path):
    """顶层目录唯一真相校验（补丁一）。"""
    violations = []
    for p in run_dir.iterdir():
        if not p.is_dir():
            continue
        name = p.name
        if name in ALLOWED_TOP_DIRS:
            continue
        hint = KNOWN_BAD_TOP_DIRS.get(name, "不在顶层目录唯一真相表内")
        violations.append((name, hint))
    return violations


def check_source_split(files):
    """分源明细命名校验（补丁二）。"""
    problems = []
    for f in files:
        if not f.startswith("生成报告/"):
            continue
        rel = f[len("生成报告/"):]
        # 平铺在生成报告根下的分源变体
        m = re.match(r"^(keyword_package|06_关键词库报告|06_keyword_data_source_log)"
                     r"[._]([^/.]+)\.(yaml|md|html)$", rel)
        if m:
            base, key, _ = m.groups()
            problems.append((f, f"分源明细必须放 生成报告/分源明细/，且 source key 只许小写英文"
                                f"（{'|'.join(sorted(ALLOWED_SOURCE_KEYS))}），当前是「{key}」"))
            continue
        if rel.startswith("分源明细/"):
            m2 = re.match(r"^分源明细/[^/]*[._]([^/.]+)\.(yaml|md|html)$", rel)
            if m2 and m2.group(1) not in ALLOWED_SOURCE_KEYS:
                problems.append((f, f"source key 只许小写英文，当前是「{m2.group(1)}」"))
    return problems


def check(run_dir: Path, contract_path: Path, forced_path=None):
    steps = parse_contract(contract_path)
    files = sorted(
        p.relative_to(run_dir).as_posix() for p in run_dir.rglob("*") if p.is_file()
    )
    run_path = forced_path or detect_path(files, run_dir)

    matched, missing, forks = set(), [], []
    skipped_steps = []

    for step_id, canonicals in steps.items():
        active = tier_active(step_id, run_path, files)
        for canonical in canonicals:
            rx, frx = path_to_regex(canonical), fork_pattern(canonical)
            hits = [f for f in files if rx.match(f)]
            variants = [f for f in files if frx.match(f) and f not in hits]
            matched.update(hits)
            matched.update(variants)

            if variants:
                forks.append((step_id, canonical, hits, variants))
            elif not hits:
                if active:
                    missing.append((step_id, canonical))
                else:
                    skipped_steps.append((step_id, canonical,
                                          STEP_TIERS.get(step_id, "required")))

    extras = [f for f in files if f not in matched and not whitelisted(f)]

    version_conflicts = []
    for f in files:
        if not f.startswith(VERSIONED_SCOPE):
            continue
        m = re.match(r"^(.*?)(_v\d+[^/.]*)(\.[^./]+)$", f)
        if m and (m.group(1) + m.group(3)) in files:
            version_conflicts.append((m.group(1) + m.group(3), f))

    return {
        "run_dir": str(run_dir),
        "run_path": run_path,
        "file_count": len(files),
        "top_dir_violations": check_top_dirs(run_dir),
        "source_split_problems": check_source_split(files),
        "forks": forks,
        "version_conflicts": version_conflicts,
        "missing": missing,
        "extras": extras,
        "skipped": skipped_steps,
    }


# ---------------------------------------------------------------- 输出


def report(res: dict) -> int:
    print("=" * 72)
    print(f"契约校验 · {res['run_dir']}")
    print(f"路径判定：{res['run_path']}　｜　扫描 {res['file_count']} 个文件")
    print("=" * 72)

    hard = False

    if res["top_dir_violations"]:
        hard = True
        print(f"\n❌ 顶层目录违规（{len(res['top_dir_violations'])} 处）—— 硬错误")
        print("-" * 72)
        print("  这一条是「切换不顺」的物理根因：每切一个案例，手都要重新找路径。")
        for name, hint in res["top_dir_violations"]:
            print(f"    {name}/  →  应为 {hint}")

    if res["forks"]:
        hard = True
        print(f"\n❌ 分叉 / 同物异名（{len(res['forks'])} 处）—— 硬错误")
        print("-" * 72)
        for step_id, canonical, hits, variants in res["forks"]:
            flag = "canonical 缺席，只有变体" if not hits else "canonical 与变体并存"
            print(f"\n  [{step_id}] {flag}")
            print(f"    契约要求: {canonical}")
            for h in hits:
                print(f"      ✅ {h}")
            for v in variants:
                print(f"      ⚠️  {v}")

    if res["source_split_problems"]:
        hard = True
        print(f"\n❌ 分源明细命名违规（{len(res['source_split_problems'])} 处）—— 硬错误")
        print("-" * 72)
        for f, why in res["source_split_problems"]:
            print(f"    {f}\n        {why}")

    if res["version_conflicts"]:
        hard = True
        print(f"\n❌ 版本并存（{len(res['version_conflicts'])} 处）—— 硬错误")
        print("-" * 72)
        for base, v in res["version_conflicts"]:
            print(f"    {base}")
            print(f"    {v}   ← 两份同时在，讲的时候必然拿错")

    if res["missing"]:
        print(f"\n⚠️  缺失（{len(res['missing'])} 处）—— 本路径下应该有却没有")
        print("-" * 72)
        for step_id, canonical in res["missing"]:
            print(f"    [{step_id}] {canonical}")

    if res["extras"]:
        print(f"\n➕ 契约外产物（{len(res['extras'])} 个）—— 逐个判：进契约，还是删")
        print("-" * 72)
        for e in res["extras"][:40]:
            print(f"    {e}")
        if len(res["extras"]) > 40:
            print(f"    …… 另有 {len(res['extras']) - 40} 个，用 --json 看全量")

    if res["skipped"]:
        print(f"\nℹ️  本路径不要求的 step（{len(res['skipped'])} 处，已静默）")

    print()
    if hard:
        print("判定：❌ 不合规 —— ⛔ 不许进入下一阶段，先修产物命名")
        return 1
    if res["missing"]:
        print("判定：⚠️ 有缺失但无分叉 —— 人工判是不是这条路径本来就不跑")
        return 2
    print("✅ 全部合规")
    return 0


def main():
    ap = argparse.ArgumentParser(description="对照 artifact_contract.md 校验 run 目录产物")
    ap.add_argument("run_dir")
    ap.add_argument("--contract", default=None)
    ap.add_argument("--path", default=None,
                    choices=["condition-first", "supply-first"],
                    help="手动指定路径，不靠自动判定")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    run_dir = Path(args.run_dir).resolve()
    if not run_dir.is_dir():
        print(f"run 目录不存在: {run_dir}", file=sys.stderr)
        return 3

    if args.contract:
        contract = Path(args.contract).resolve()
    else:
        contract = None
        # 优先找脚本自己旁边的 templates/
        here = Path(__file__).resolve().parent.parent / "templates" / "artifact_contract.md"
        if here.is_file():
            contract = here
        else:
            for parent in [run_dir, *run_dir.parents]:
                cand = parent / "00-工具包基础" / "templates" / "artifact_contract.md"
                if cand.is_file():
                    contract = cand
                    break
    if contract is None or not contract.is_file():
        print("找不到 artifact_contract.md，请用 --contract 指定", file=sys.stderr)
        return 3

    res = check(run_dir, contract, args.path)

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2, default=list))
        return 1 if (res["forks"] or res["version_conflicts"]
                     or res["top_dir_violations"]
                     or res["source_split_problems"]) else 0

    return report(res)


if __name__ == "__main__":
    sys.exit(main())
