from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT_PATH = SKILL_DIR / "scripts" / "normalize_xiyou_export.py"
SPEC = importlib.util.spec_from_file_location("normalize_xiyou_export", SCRIPT_PATH)
if SPEC is None or SPEC.loader is None:  # pragma: no cover
    raise RuntimeError(f"无法加载 {SCRIPT_PATH}")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

ASINS = ["B000000001", "B000000002"]
SUFFIXES = [
    "流量份额",
    "流量占比",
    "自然排名",
    "自然排名(页码-页内排名)",
    "SP广告排名",
    "SP广告排名(页码-页内排名)",
    "展示位置",
]

BASE_COLUMNS = [
    "关键词 (数据来源于西柚洞察)",
    "翻译",
    "词标签",
    "相关性得分",
    "相关性档位",
    "流量总和",
    "周平均关键词排名",
    "周平均搜索量",
    "CPC建议竞价($)",
    "建议竞价范围($)",
    "点击转化率(均值)",
    "周平均竞争难度",
    "竞争难度档位",
    "自然位滚动率",
    "Top3周平均点击份额",
    "Top3周平均转化份额",
    "Top3 ASIN",
    "asin数量",
]


def source_row(
    keyword: str | None,
    *,
    direct_cvr: str | None,
    avg_rank: int | None,
    search_volume: int,
    asin_signals: bool = True,
) -> dict[str, object]:
    row: dict[str, object] = {
        "关键词 (数据来源于西柚洞察)": keyword,
        "翻译": "抽屉隔板" if keyword else None,
        "词标签": "core" if keyword else None,
        "相关性得分": 95 if keyword else None,
        "相关性档位": "强相关" if keyword else None,
        "流量总和": 1200 if keyword else None,
        "周平均关键词排名": avg_rank,
        "周平均搜索量": search_volume,
        "CPC建议竞价($)": 1.25 if keyword else None,
        "建议竞价范围($)": "$0.90-$1.60" if keyword else None,
        "点击转化率(均值)": direct_cvr,
        "周平均竞争难度": 67 if keyword else None,
        "竞争难度档位": "中等" if keyword else None,
        "自然位滚动率": "18%" if keyword else None,
        "Top3周平均点击份额": "51%" if keyword else None,
        "Top3周平均转化份额": "66%" if keyword else None,
        "Top3 ASIN": ",".join(ASINS) if keyword else None,
        "asin数量": 2 if keyword else None,
        "运营备注": "synthetic unknown column" if keyword else None,
    }
    for asin in ASINS:
        for suffix in SUFFIXES:
            row[f"{asin}-{suffix}"] = None
    if keyword and asin_signals:
        row[f"{ASINS[0]}-流量份额"] = "20%"
        row[f"{ASINS[0]}-流量占比"] = "12%"
        row[f"{ASINS[0]}-自然排名"] = 0
        row[f"{ASINS[0]}-自然排名(页码-页内排名)"] = "0-0"
        row[f"{ASINS[0]}-展示位置"] = "自然"
        row[f"{ASINS[1]}-SP广告排名"] = 5
        row[f"{ASINS[1]}-SP广告排名(页码-页内排名)"] = "1-5"
        row[f"{ASINS[1]}-展示位置"] = "SP"
    return row


def write_workbook(path: Path, layout: str) -> None:
    rows = [
        source_row("Drawer-Divider", direct_cvr=None, avg_rank=0, search_volume=900),
        source_row(
            "drawer divider",
            direct_cvr="12%",
            avg_rank=3,
            search_volume=880,
            asin_signals=False,
        ),
        source_row(None, direct_cvr=None, avg_rank=None, search_volume=0),
    ]
    if layout == "by_asin_grouped":
        asin_columns = [f"{asin}-{suffix}" for asin in ASINS for suffix in SUFFIXES]
        real_export_aliases = {
            "周平均关键词排名": "关键词排名",
            "周平均搜索量": "周搜索量",
            "周平均竞争难度": "竞争难度",
            "Top3周平均点击份额": "Top3 点击份额",
            "Top3周平均转化份额": "Top3 转化份额",
        }
    elif layout == "by_metric_grouped":
        asin_columns = [f"{asin}-{suffix}" for suffix in SUFFIXES for asin in ASINS]
        real_export_aliases = {}
    else:  # pragma: no cover
        raise ValueError(layout)
    columns = [real_export_aliases.get(column, column) for column in BASE_COLUMNS] + asin_columns + ["运营备注"]
    exported_rows = [
        {real_export_aliases.get(key, key): value for key, value in row.items()}
        for row in rows
    ]
    frame = pd.DataFrame([{column: row.get(column) for column in columns} for row in exported_rows])
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="多ASIN对比", index=False)


class NormalizeXiyouExportTests(unittest.TestCase):
    def run_layout_case(self, layout: str) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            input_path = root / f"xiyou_{layout}.xlsx"
            output_dir = root / "normalized"
            source_log_path = root / "06_keyword_data_source_log_xiyou.yaml"
            write_workbook(input_path, layout)

            manifest = MODULE.normalize_export(
                input_path,
                output_dir,
                source_id="SRC-XIYOU-FILE-TEST-001",
                as_of="2026-08-09T12:00:00+08:00",
                period_month="2026-08",
                marketplace="US",
                run_id="RUN-XIYOU-SYNTHETIC",
                source_relative_path=f"关键词导出/西柚找词/{input_path.name}",
                source_log_path=source_log_path,
            )

            self.assertEqual(layout, manifest["layout"])
            self.assertEqual(3, manifest["raw_row_count"])
            self.assertEqual(1, manifest["blank_keyword_count"])
            self.assertEqual(0, manifest["invalid_row_count"])
            self.assertEqual(2, manifest["normalized_valid_row_count"])
            self.assertEqual(1, manifest["unique_normalized_keyword_count"])
            self.assertEqual(1, manifest["merged_duplicate_row_count"])
            self.assertTrue(manifest["raw_row_conservation"]["passed"])

            evidence_check = manifest["asin_evidence_conservation"]
            self.assertEqual(4, evidence_check["expected_rows"])
            self.assertEqual(4, evidence_check["actual_rows"])
            self.assertTrue(evidence_check["passed"])

            expected_sha = "sha256:" + hashlib.sha256(input_path.read_bytes()).hexdigest()
            self.assertEqual(expected_sha, manifest["source_sha256"])
            self.assertEqual("SRC-XIYOU-FILE-TEST-001", manifest["source_id"])
            self.assertEqual("2026-08", manifest["period"]["month"])
            self.assertEqual(
                ["运营备注"],
                [item["header"] for item in manifest["unknown_columns"]],
            )

            keywords = pd.read_csv(
                output_dir / "xiyou_keywords_normalized.csv",
                dtype=object,
                encoding="utf-8-sig",
            )
            evidence = pd.read_csv(
                output_dir / "xiyou_keyword_asin_evidence.csv",
                dtype=object,
                encoding="utf-8-sig",
            )
            self.assertEqual(2, len(keywords))
            self.assertEqual(4, len(evidence))
            self.assertTrue((keywords["source_id"] == "SRC-XIYOU-FILE-TEST-001").all())
            self.assertTrue((keywords["period_month"] == "2026-08").all())
            self.assertTrue((keywords["source_sha256"] == expected_sha).all())

            first = keywords.loc[keywords["source_row"].astype(int) == 2].iloc[0]
            second = keywords.loc[keywords["source_row"].astype(int) == 3].iloc[0]
            self.assertTrue(pd.isna(first["click_conversion_rate_mean"]))
            self.assertEqual("missing", first["click_conversion_rate_mean_status"])
            self.assertAlmostEqual(0.66, float(first["top3_conversion_share"]))
            self.assertAlmostEqual(0.90, float(first["bid_low"]))
            self.assertAlmostEqual(1.60, float(first["bid_high"]))
            self.assertEqual(
                "xiyou_top3_conversion_concentration_not_cvr",
                first["top3_conversion_share_semantic"],
            )
            self.assertAlmostEqual(0.12, float(second["click_conversion_rate_mean"]))
            self.assertEqual(
                "xiyou_click_conversion_rate_mean_not_amazon_account_cvr",
                second["click_conversion_rate_mean_semantic"],
            )

            self.assertTrue(pd.isna(first["avg_keyword_rank"]))
            self.assertEqual("not_observed_zero_rank", first["avg_keyword_rank_status"])
            zero_rank = evidence.loc[
                (evidence["source_row"].astype(int) == 2)
                & (evidence["asin"] == ASINS[0])
            ].iloc[0]
            self.assertTrue(pd.isna(zero_rank["organic_rank"]))
            self.assertEqual("not_observed_zero_rank", zero_rank["organic_rank_status"])
            self.assertTrue(pd.isna(zero_rank["organic_rank_display"]))
            self.assertEqual(
                "not_observed_zero_rank",
                zero_rank["organic_rank_display_status"],
            )

            source_log = json.loads(source_log_path.read_text(encoding="utf-8"))
            self.assertEqual("xiyou", source_log["source_mode"])
            source = source_log["sources"][0]
            self.assertEqual("SRC-XIYOU-FILE-TEST-001", source["source_id"])
            self.assertEqual(expected_sha, source["file"]["sha256"])
            self.assertEqual("2026-08", source["period"]["month"])
            self.assertEqual(4, source["row_counts"]["asin_evidence_rows"])
            self.assertEqual("运营备注", source["unknown_columns"][0]["header"])

    def test_by_asin_grouped_layout(self) -> None:
        self.run_layout_case("by_asin_grouped")

    def test_by_metric_grouped_layout(self) -> None:
        self.run_layout_case("by_metric_grouped")


if __name__ == "__main__":
    unittest.main()
