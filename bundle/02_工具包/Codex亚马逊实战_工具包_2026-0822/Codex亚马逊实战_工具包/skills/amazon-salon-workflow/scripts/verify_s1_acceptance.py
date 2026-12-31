#!/usr/bin/env python3
"""S1 阶段验收自检：只读，不修改任何文件，不达标返回非零码。

覆盖 report_depth_and_demo_policy.md 里那些"写进文档也防不住"的项：

  C1  深度下限（§3.1 / §3.0 演示档）
  C2  五维加权分能否用所列权重与单项分复现（防"勾了但没算"）
  C3  九项 MCP 取数下限（尤其第 9 项最晚下单日）
  C4  必出判据关键词（最强反方 / Pass-Hold-Stop / 允许到岸成本 / 覆盖率降级）
  C5  报告与 state 里的相对路径能否从 run 根解析（防媒体目录落错层）
  C6  汇率是否绑定快照、有无硬编码
  C7  验收勾选是否附了算式/数值/路径（防"勾了但没算"）

用法：
    python scripts/verify_s1_acceptance.py salon_runs/2026-08-02_condition_first_intake
    python scripts/verify_s1_acceptance.py <run_dir> --mode salon_live   # 覆盖模式判定

FAIL 阻断验收，WARN 只提示。任一 FAIL 即退出码 1。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    print("FAIL: 需要 PyYAML。运行  pip install pyyaml")
    raise SystemExit(1)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


# ---------------------------------------------------------------- 下限表

# (最少行数, 最少表格数据行, 最少二级以上标题)
FLOORS_FULL = {
    "stage": (300, 120, 25),
    "market": (250, 100, 20),
    "keyword": (200, 0, 15),
    "listing": (200, 50, 20),
    "ad": (250, 90, 20),
}
# salon_live：行数与表格行放宽，标题数不变（policy §3.0「少一个章节判不合格，行数少不算」）
FLOORS_LIVE = {
    "stage": (90, 40, 25),
    "market": (80, 33, 20),
    "keyword": (70, 0, 15),
    "listing": (70, 17, 20),
    "ad": (80, 30, 20),
}

REPORT_PATTERNS = [
    ("stage", re.compile(r"^阶段_S1.*\.md$")),
    ("market", re.compile(r"^01_.*市场穿透.*\.md$")),
    ("keyword", re.compile(r".*关键词库报告.*\.md$")),
    ("listing", re.compile(r".*Listing文案.*\.md$")),
    ("ad", re.compile(r".*广告架构.*\.md$")),
]

# 产出目录锚点：这些前缀的相对路径必须能从 run 根解析
OUTPUT_DIR_PREFIXES = ("产品资料/", "生成报告/", "bulk/", "产品垫图/", "outputs/")

ASIN_RE = re.compile(r"\bB0[A-Z0-9]{8}\b")
# 节点号可能写在 "节点 X"、"Cable Raceways（X）"、"node X" 等位置，窗口放宽到 60 字符双向
NODE_RE = re.compile(
    r"(?:(?:node|节点|类目|category)[^\n]{0,60}?(\d{7,11})|(\d{7,11})[^\n]{0,20}?(?:node|节点))",
    re.IGNORECASE,
)
FX_SUSPECT_RE = re.compile(r"(?<![\d.])([67]\.\d{1,2})(?![\d])")


class Findings:
    def __init__(self) -> None:
        self.fails: list[str] = []
        self.warns: list[str] = []
        self.notes: list[str] = []

    def fail(self, check: str, msg: str) -> None:
        self.fails.append(f"[{check}] {msg}")

    def warn(self, check: str, msg: str) -> None:
        self.warns.append(f"[{check}] {msg}")

    def note(self, msg: str) -> None:
        self.notes.append(msg)


# ---------------------------------------------------------------- 工具

def metrics(path: Path) -> tuple[int, int, int]:
    """返回 (行数, 表格数据行, 二级以上标题数)。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    rows = sum(1 for ln in lines if ln.lstrip().startswith("|"))
    heads = sum(1 for ln in lines if ln.startswith("##"))
    return len(lines), rows, heads


def report_kind(name: str) -> str | None:
    for kind, pattern in REPORT_PATTERNS:
        if pattern.match(name):
            return kind
    return None


def read_state(run_dir: Path) -> dict:
    state_path = run_dir / "workflow_state.yaml"
    if not state_path.exists():
        return {}
    try:
        return yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return {}


def concat_reports(reports_dir: Path) -> str:
    parts = []
    for path in sorted(reports_dir.rglob("*")):
        if path.suffix.lower() in {".md", ".yaml", ".yml"} and path.is_file():
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


# ---------------------------------------------------------------- C1

def check_depth(reports_dir: Path, mode: str, f: Findings) -> None:
    floors = FLOORS_FULL if mode == "full_delivery" else FLOORS_LIVE
    seen = set()
    for path in sorted(reports_dir.glob("*.md")):
        kind = report_kind(path.name)
        ln, rows, heads = metrics(path)
        if kind is None:
            f.note(f"  · {path.name}: {ln} 行 / {rows} 表行 / {heads} 标题（中间产物，不设下限）")
            continue
        seen.add(kind)
        min_ln, min_rows, min_heads = floors[kind]
        bad = []
        if ln < min_ln:
            bad.append(f"行 {ln}<{min_ln}")
        if rows < min_rows:
            bad.append(f"表行 {rows}<{min_rows}")
        if heads < min_heads:
            bad.append(f"标题 {heads}<{min_heads}")
        if bad:
            f.fail("C1", f"{path.name} 未达 {mode} 下限：{'、'.join(bad)}")
        else:
            f.note(f"  ✓ {path.name}: {ln}/{rows}/{heads} 达标")

    if "stage" not in seen:
        f.fail("C1", "缺少 阶段_S1_*.md 阶段综合报告")


# ---------------------------------------------------------------- C2

def check_scores(reports_dir: Path, f: Findings) -> None:
    sel = reports_dir / "00_product_selection.yaml"
    if not sel.exists():
        f.fail("C2", "缺少 00_product_selection.yaml，无法复算五维加权分")
        return
    try:
        data = yaml.safe_load(sel.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        f.fail("C2", f"00_product_selection.yaml 解析失败：{exc}")
        return

    weights = data.get("scoring_weights") or {}
    if not weights:
        f.fail("C2", "00_product_selection.yaml 缺 scoring_weights")
        return

    total_w = round(sum(weights.values()), 6)
    if abs(total_w - 1.0) > 1e-6:
        f.fail("C2", f"权重合计 {total_w} ≠ 1.00：{weights}")

    candidates = data.get("candidates") or []
    if not candidates:
        f.fail("C2", "00_product_selection.yaml 无 candidates")
        return

    md_path = reports_dir / "00_选品推荐报告.md"
    md_text = md_path.read_text(encoding="utf-8", errors="replace") if md_path.exists() else ""

    prev_score = None
    for cand in candidates:
        rank = cand.get("rank")
        name = cand.get("product_direction", f"rank {rank}")
        scores = cand.get("scores") or {}
        stated = cand.get("weighted_score")

        missing = set(weights) - set(scores)
        if missing:
            f.fail("C2", f"#{rank} {name} 缺单项分：{sorted(missing)}")
            continue

        recomputed = round(sum(scores[k] * weights[k] for k in weights), 4)
        if stated is None:
            f.fail("C2", f"#{rank} {name} 缺 weighted_score（应为 {recomputed}）")
        elif abs(float(stated) - recomputed) > 0.01:
            detail = " + ".join(f"{scores[k]}×{weights[k]}" for k in weights)
            f.fail(
                "C2",
                f"#{rank} {name} 加权分不可复现：写 {stated}，按所列单项分与权重应为 {recomputed}"
                f"（{detail}）。差 {round(float(stated) - recomputed, 4)}——"
                f"要么单项分写错，要么加权算错，必须定位是哪一个",
            )
        else:
            f.note(f"  ✓ #{rank} 加权分 {stated} 可复现")

        # 排名与分数是否同序
        if prev_score is not None and stated is not None and float(stated) > prev_score + 1e-9:
            f.fail("C2", f"#{rank} 加权分 {stated} 高于前一名 {prev_score}，排名与分数不同序")
        if stated is not None:
            prev_score = float(stated)

        # MD 报告是否与 YAML 同值。MD 常按 1 位小数显示（69.75 → 69.8），
        # 故按数值容差比对而非字符串匹配，避免 round() 的银行家舍入误判。
        if md_text and stated is not None:
            md_numbers = [float(n) for n in re.findall(r"\d+\.\d+", md_text)]
            if not any(abs(n - float(stated)) <= 0.05 for n in md_numbers):
                f.warn(
                    "C2",
                    f"#{rank} 的加权分 {stated} 在 00_选品推荐报告.md 中找不到相符数值"
                    f"（容差 ±0.05），MD 与 YAML 可能不同步",
                )


# ---------------------------------------------------------------- C3

def check_mcp_floors(reports_dir: Path, mode: str, f: Findings) -> None:
    market = next(iter(reports_dir.glob("01_*市场穿透*.md")), None)
    if market is None:
        f.fail("C3", "缺少 01_*市场穿透*.md，无法核九项取数下限")
        return

    text = market.read_text(encoding="utf-8", errors="replace")
    logs = "\n".join(
        p.read_text(encoding="utf-8", errors="replace")
        for p in reports_dir.glob("*data_source_log.yaml")
    )
    both = text + "\n" + logs
    full = mode == "full_delivery"

    # 1 类目节点横向对比
    nodes = {n for pair in NODE_RE.findall(both) for n in pair if n}
    need_nodes = 3 if full else 1
    if len(nodes) < need_nodes:
        f.fail("C3", f"第1项 类目节点横向对比：{len(nodes)} 个 < {need_nodes} 个（{sorted(nodes)}）")

    # 2 竞品明细
    asins = set(ASIN_RE.findall(both))
    need_asins = 15 if full else 5
    if len(asins) < need_asins:
        f.fail("C3", f"第2项 竞品明细：{len(asins)} 个 ASIN < {need_asins} 个")

    # 3 变体穿透
    if "product_variations" not in both and "变体" not in text:
        f.fail("C3", "第3项 变体穿透：未见 product_variations 调用或变体章节")

    # 4 上架日期分层
    if not re.search(r"上架日期分层|近两年新链接|online_date", both):
        f.fail("C3", "第4项 上架日期分层：未见「近两年新链接 vs 老链接」的分层分析")

    # 5 双时间窗
    if full and not re.search(r"旺季月|category_report_from_history", both):
        f.fail("C3", "第5项 双时间窗：缺旺季月 Top100 对照（full_delivery 必须）")

    # 6 月度趋势
    if not re.search(r"category_trend|个月.*趋势|月度趋势|24 ?个月|12 ?个月", both):
        f.fail("C3", "第6项 类目月度趋势：未见趋势曲线")

    # 7 评论样本
    need_reviews = 100 if full else 30
    counts = [int(n) for n in re.findall(r"(\d{2,6})\s*条(?:真实)?(?:评价|评论)", both)]
    if not counts:
        f.fail("C3", f"第7项 评论样本：未见「N 条评论」的取数记录（需 ≥{need_reviews}）")
    elif max(counts) < need_reviews:
        f.fail("C3", f"第7项 评论样本：最大 {max(counts)} 条 < {need_reviews} 条")

    # 8 关键词侧信号
    if not re.search(r"keyword_list|keyword_trend|category_keywords|SIF|搜索量", both):
        f.fail("C3", "第8项 关键词侧信号：未见任何关键词取数")

    # 9 最晚下单日（两种模式都必须，且必须给判定）
    stage_text = "\n".join(
        p.read_text(encoding="utf-8", errors="replace") for p in reports_dir.glob("阶段_S1*.md")
    )
    scope = both + "\n" + stage_text
    if "最晚下单日" not in scope:
        f.fail(
            "C3",
            "第9项 最晚下单日：完全缺失。policy §3.3 明确「不得跳过本项」——"
            "提前期未确认时也必须写明未确认 + 列出确认后需重算的项",
        )
    elif not re.search(r"来得及|来不及|需换快船|赶得上|赶不上", scope):
        f.fail(
            "C3",
            "第9项 最晚下单日：只列了日期没给判定。policy 要求「判定必须给结论，"
            "不能只列日期让读者自己算」",
        )
    elif re.search(r"不写最晚下单日|无法反推最晚下单日", scope) and not re.search(
        r"确认后.*重算|需要重算的项|重算.*下单日", scope
    ):
        f.fail("C3", "第9项 最晚下单日：降级输出未列出「提前期确认后需重算的项」")


# ---------------------------------------------------------------- C4

# (标签, 正则, 适用报告)  —— market 专属项来自 evidence-grade-market-research 的证据级八条
REQUIRED_CRITERIA = [
    ("最强反方", r"最强反方|最强反对意见", {"stage", "market"}),
    ("Pass/Hold/Stop 三档", r"Pass.{0,8}Hold.{0,8}Stop|Hold.{0,6}\|.{0,6}Stop", {"stage", "market"}),
    ("允许到岸成本倒算", r"允许到岸成本|允许成本|可承受上限|成本承受|倒算", {"stage", "market"}),
    ("覆盖率降级", r"覆盖率|证据覆盖|降级", {"stage", "market"}),
    ("未知属性组（不加分、不重新分配）", r"未知组|未知属性|Unknown\s*组|未知项", {"market"}),
    ("归一化单价", r"归一化|单件折算|每盒价|单位折算", {"market"}),
    ("winner/survivor/weak 三档队列", r"winner|幸存者|胜出者|weak", {"market"}),
]


def check_criteria(reports_dir: Path, f: Findings) -> None:
    targets = [("stage", p) for p in reports_dir.glob("阶段_S1*.md")]
    targets += [("market", p) for p in reports_dir.glob("01_*市场穿透*.md")]
    for kind, path in targets:
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern, scope in REQUIRED_CRITERIA:
            if kind in scope and not re.search(pattern, text, re.IGNORECASE):
                f.fail("C4", f"{path.name} 缺必出判据：{label}")
        # 禁写项
        if re.search(r"利润测算|利润预测", text) and "不是利润" not in text:
            f.fail("C4", f"{path.name} 出现「利润测算/预测」字样，policy 要求只写「允许成本情景模型」")


# ---------------------------------------------------------------- C8

# 固定模块契约：templates/s1_report_module_contract.yaml
# 既有 C1 管深度（行数够不够），C8 管形状（板块齐不齐、顺序对不对）。
# 300 行可以是老板一眼能决策的报告，也可以是一堆数据堆着 —— 行数达标不等于能用。

MODULE_CONTRACT_REL = "templates/s1_report_module_contract.yaml"


def _find_module_contract(run_dir: Path) -> Path | None:
    """从 run 目录和脚本位置双向上溯找契约文件。"""
    cands = []
    for base in (run_dir, Path(__file__).resolve().parent):
        p = base
        for _ in range(6):
            cands.append(p / MODULE_CONTRACT_REL)
            p = p.parent
    return next((c for c in cands if c.exists()), None)


def check_modules(run_dir: Path, reports_dir: Path, f: Findings) -> None:
    # ⛔ 只数本检查自己新增的 FAIL。早期版本用 `if not f.fails` 判成功，
    #   结果只要 C1–C4 有任何失败，C8 的通过提示就永远不打印 ——
    #   别的检查一挂就看不出 C8 到底过没过。
    fails_before = len(f.fails)
    contract_path = _find_module_contract(run_dir)
    if contract_path is None:
        f.warn("C8", f"跳过：找不到 {MODULE_CONTRACT_REL}")
        return
    try:
        contract = yaml.safe_load(contract_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        f.fail("C8", f"模块契约解析失败：{e}")
        return

    stage = sorted(reports_dir.glob("阶段_S1*.md"))
    if not stage:
        f.fail("C8", "缺少 阶段_S1_选品可行性研究报告.md，无法做模块结构检查")
        return
    path = stage[0]
    text = path.read_text(encoding="utf-8", errors="replace")

    # 顶部判定 → 是否负面
    verdicts = contract.get("verdicts", {})
    hit_verdict, negative = None, None
    for _key, v in verdicts.items():
        if v.get("label") and v["label"] in text:
            hit_verdict, negative = v["label"], bool(v.get("negative"))
            break
    if hit_verdict is None:
        f.fail("C8", f"{path.name} 顶部没有明确判定徽章，"
                     f"应为：{'／'.join(v['label'] for v in verdicts.values())}")

    # ⛔ 必须先按 Markdown 标题切段，再只对**标题**做匹配。
    #   早期版本直接拿正则在全文找子串，结果 M08 的「市场容量」命中了
    #   M03 口径注释里的「不是全市场容量」，位置回退 → 误报顺序错乱、
    #   段落被切成两个字 → 必含要素全查不到。教训：模块识别只认标题。
    sections: list[tuple[str, str]] = []          # (标题文本, 段落正文)
    heads = list(re.finditer(r"^(#{1,6})[ \t]+(.+?)[ \t]*$", text, re.MULTILINE))
    if heads:
        preamble = text[:heads[0].start()]
        sections.append((heads[0].group(2), preamble + text[heads[0].start():
                        (heads[1].start() if len(heads) > 1 else len(text))]))
        for i, h in enumerate(heads[1:], start=1):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            sections.append((h.group(2), text[h.start():end]))

    modules = sorted(contract.get("modules", []), key=lambda m: m.get("order", 0))
    seen: list[tuple[int, str]] = []              # (段落序号, 模块ID)

    for m in modules:
        mid, title = m.get("id", "?"), m.get("title", "")
        if m.get("required", "always") == "if_negative" and negative is not True:
            continue

        idx = next((i for i, (head, _) in enumerate(sections)
                    if re.search(m["match"], head, re.IGNORECASE)), None)
        if idx is None:
            f.fail("C8", f"{path.name} 缺模块 {mid} 「{title}」")
            continue
        seen.append((idx, mid))

        body = sections[idx][1]
        for req in m.get("must_contain", []):
            if not re.search(req["pattern"], body, re.IGNORECASE):
                f.fail("C8", f"{path.name} 模块 {mid}「{title}」缺要素：{req['label']}")

    # 顺序检查：按正文出现次序排出来的模块序列，应与契约 order 一致
    by_text = [mid for _, mid in sorted(seen)]
    by_contract = [mid for _, mid in seen]
    if by_text != by_contract:
        f.fail("C8", f"{path.name} 模块顺序错乱。正文实际次序："
                     f"{' → '.join(by_text)}；契约要求："
                     f"{' → '.join(by_contract)}。老板视图（M01/M02）必须在最前")

    # 双重增长基准闸门
    gm = re.search(r"增长跑赢|双重(增长)?基准|跑赢.{0,6}类目", text, re.IGNORECASE)
    if gm:
        seg = text[gm.start():gm.start() + 3000]
        missing_bench = re.search(r"数据缺失|无法比较|未取得|未确认", seg)
        if missing_bench and hit_verdict == "建议投入":
            f.fail("C8", "双重增长基准存在数据缺失，判定却是「建议投入」；"
                         "缺基准时无法区分「这个细分在涨」与「整个盘子在涨」")

    if len(f.fails) == fails_before:
        f.note(f"  C8 模块结构：{len(seen)} 个模块齐全、顺序正确"
               f"（判定：{hit_verdict}；契约 {contract_path.name}）")


# ---------------------------------------------------------------- C5

# 必须以已知产出目录开头、以文件扩展名结尾；不吃空格/引号/标签，避免贪婪吞掉后文
PATH_RE = re.compile(
    r"(?:" + "|".join(re.escape(p) for p in OUTPUT_DIR_PREFIXES) + r")"
    r"[^\s\"'\)\`<>|,;：、]+?"
    r"\.(?:md|ya?ml|xlsx|html?|json|jpe?g|png|webp|mp4|csv)"
)


def check_paths(run_dir: Path, f: Findings) -> None:
    """report/HTML 正文里的引用断链算 FAIL；workflow_state 里的产物声明只算 WARN
    （声明的是"该步骤产物应落在哪"，步骤没跑时文件本就不存在）。"""
    cited: dict[str, set[str]] = {}
    declared: dict[str, set[str]] = {}
    for path in sorted(run_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".md", ".yaml", ".yml", ".html"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        bucket = declared if path.name == "workflow_state.yaml" else cited
        for ref in PATH_RE.findall(text):
            if "{" in ref or "*" in ref:
                continue  # 模板占位
            bucket.setdefault(ref, set()).add(path.name)

    for ref, sources in sorted(cited.items()):
        if not (run_dir / ref).exists():
            f.fail(
                "C5",
                f"正文引用断链：{ref}（被 {', '.join(sorted(sources)[:3])} 引用）"
                f"——检查该目录是否落到了 run 目录之外",
            )
    for ref, _ in sorted(declared.items()):
        if not (run_dir / ref).exists() and ref not in cited:
            f.warn("C5", f"workflow_state 声明的产物尚不存在：{ref}（对应步骤未执行时属正常）")

    total = len(cited)
    if total:
        ok = sum(1 for r in cited if (run_dir / r).exists())
        f.note(f"  ✓ 正文相对路径引用 {ok}/{total} 可从 run 根解析")


# ---------------------------------------------------------------- C6

def check_checkboxes(reports_dir: Path, f: Findings) -> None:
    """C7 空勾检测：打勾的验收项必须带算式/数值/路径，否则是自述不是验证。"""
    # 至少要有一个数字、等号、斜杠路径或百分号才算带了证据
    has_evidence = re.compile(r"\d|=|/|%|\.md|\.yaml")
    empty: list[str] = []
    for path in sorted(reports_dir.glob("*.md")):
        for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            stripped = line.strip()
            if not re.match(r"^[-*]\s*\[[xX]\]", stripped):
                continue
            body = re.sub(r"^[-*]\s*\[[xX]\]\s*", "", stripped)
            if not has_evidence.search(body):
                empty.append(f"{path.name}:{i} {body[:52]}")
    if empty:
        f.warn(
            "C7",
            f"空勾 {len(empty)} 处（打勾但未附算式/数值/路径，属自述非验证）："
            f"{empty[0]}" + (f" 等" if len(empty) > 1 else ""),
        )
        for item in empty[1:6]:
            f.warn("C7", f"  同上：{item}")
    else:
        f.note("  ✓ 验收勾选均带证据")


def check_fx(run_dir: Path, reports_dir: Path, f: Findings) -> None:
    body = concat_reports(reports_dir)
    needs_fx = bool(re.search(r"¥|CNY|人民币", body)) and bool(re.search(r"\$|USD", body))
    snapshot = run_dir / "fx_rate_snapshot.yaml"

    if needs_fx and not snapshot.exists():
        f.fail("C6", "报告含 CNY↔USD 换算但缺 fx_rate_snapshot.yaml（policy §3.4 强制）")
        return
    if not snapshot.exists():
        return

    rate_lines = [
        ln for ln in body.splitlines()
        if re.search(r"汇率|换汇|÷|/ ?[67]\.", ln) and FX_SUSPECT_RE.search(ln)
    ]
    unbound = [
        ln.strip()[:90] for ln in rate_lines
        if not re.search(r"快照|snapshot|fx_rate|effective_purchase_rate|缓冲", ln)
    ]
    if unbound:
        f.warn("C6", f"疑似未绑定快照的汇率数字 {len(unbound)} 处，首条：{unbound[0]}")
    else:
        f.note("  ✓ 汇率均绑定快照且带口径标注")


# ---------------------------------------------------------------- main

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path, help="run 目录，例如 salon_runs/2026-08-02_xxx")
    parser.add_argument("--mode", choices=["full_delivery", "salon_live"], help="覆盖模式判定")
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    if not run_dir.is_dir():
        print(f"FAIL: run 目录不存在：{run_dir}")
        return 1
    reports_dir = run_dir / "生成报告"
    if not reports_dir.is_dir():
        print(f"FAIL: 缺少 {reports_dir}")
        return 1

    state = read_state(run_dir)
    mode = args.mode or state.get("run_mode") or "full_delivery"
    if mode not in FLOORS_FULL and mode not in ("full_delivery", "salon_live"):
        mode = "full_delivery"

    f = Findings()
    print(f"S1 验收自检｜run={run_dir.name}｜模式={mode}")
    print("=" * 72)

    check_depth(reports_dir, mode, f)
    check_scores(reports_dir, f)
    check_mcp_floors(reports_dir, mode, f)
    check_criteria(reports_dir, f)
    check_modules(run_dir, reports_dir, f)
    check_paths(run_dir, f)
    check_checkboxes(reports_dir, f)
    check_fx(run_dir, reports_dir, f)

    if f.notes:
        print("\n明细：")
        for n in f.notes:
            print(n)
    if f.warns:
        print(f"\nWARN（{len(f.warns)}）：")
        for w in f.warns:
            print(f"  ! {w}")
    if f.fails:
        print(f"\nFAIL（{len(f.fails)}）：")
        for x in f.fails:
            print(f"  ✗ {x}")
        print("\n" + "=" * 72)
        print(f"结果：不达标，{len(f.fails)} 项阻断。stage_acceptance.S1 不得写 accepted。")
        return 1

    print("\n" + "=" * 72)
    print("结果：全部通过，S1 可进入验收。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
