#!/usr/bin/env python3
"""Deterministically validate Listing copy limits and obvious text risks.

The script intentionally validates only reproducible properties: Unicode code
point counts, UTF-8 byte counts, configured blacklist matches, title special
characters, repeated meaningful title tokens, and obvious title/highlight
overlap. It does not decide whether a product claim is true or whether a
platform will index a term.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


TITLE_LIMIT = 75
HIGHLIGHTS_LIMIT = 125
BULLET_LIMIT = 500
ST_BYTES_LIMIT = 249
TITLE_SPECIAL_CHARACTERS = set("!$?_{}^¬¦")
STOPWORDS = {
    "a", "an", "and", "as", "at", "by", "for", "from", "in", "of",
    "on", "or", "the", "to", "with",
}


def add_check(results: list[dict[str, Any]], level: str, check: str, message: str, **details: Any) -> None:
    entry: dict[str, Any] = {"level": level, "check": check, "message": message}
    if details:
        entry["details"] = details
    results.append(entry)


def text_tokens(value: str) -> list[str]:
    return [token.lower() for token in re.findall(r"[A-Za-z0-9+]+", value) if token.lower() not in STOPWORDS]


def validate_sku(sku: dict[str, Any], blacklist_terms: list[str]) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    sku_id = str(sku.get("sku") or sku.get("asin") or "UNNAMED")
    title = sku.get("title")
    highlights = sku.get("item_highlights")
    bullets = sku.get("bullets", [])
    search_terms = sku.get("search_terms", "")

    if not isinstance(title, str) or not title.strip():
        add_check(checks, "fail", "title_present", "Title is required and must be a non-empty string.")
        title = ""
    if not isinstance(highlights, str) or not highlights.strip():
        add_check(checks, "fail", "highlights_present", "Item Highlights is required and must be a non-empty string.")
        highlights = ""
    if not isinstance(bullets, list):
        add_check(checks, "fail", "bullets_type", "Bullets must be a JSON array.")
        bullets = []
    if not isinstance(search_terms, str):
        add_check(checks, "fail", "search_terms_type", "Search Terms must be a string.")
        search_terms = ""

    title_count = len(title)
    highlights_count = len(highlights)
    st_bytes = len(search_terms.encode("utf-8"))
    metrics = {
        "title_unicode_code_points": title_count,
        "item_highlights_unicode_code_points": highlights_count,
        "search_terms_utf8_bytes": st_bytes,
        "bullet_unicode_code_points": [len(str(bullet)) for bullet in bullets],
    }

    add_check(
        checks,
        "pass" if title_count <= TITLE_LIMIT else "fail",
        "title_length",
        f"Title has {title_count}/{TITLE_LIMIT} Unicode code points.",
    )
    add_check(
        checks,
        "pass" if highlights_count <= HIGHLIGHTS_LIMIT else "fail",
        "highlights_length",
        f"Item Highlights has {highlights_count}/{HIGHLIGHTS_LIMIT} Unicode code points.",
    )
    add_check(
        checks,
        "pass" if st_bytes <= ST_BYTES_LIMIT else "fail",
        "search_terms_utf8_bytes",
        f"Search Terms uses {st_bytes}/{ST_BYTES_LIMIT} UTF-8 bytes.",
    )

    if not bullets:
        add_check(checks, "fail", "bullets_present", "At least one Bullet is required.")
    elif len(bullets) > 5:
        add_check(checks, "warn", "bullet_count", f"Found {len(bullets)} Bullets; confirm category capability before upload.")
    else:
        add_check(checks, "pass", "bullet_count", f"Found {len(bullets)} Bullet(s).")
    for index, bullet in enumerate(bullets, start=1):
        text = str(bullet)
        count = len(text)
        add_check(
            checks,
            "pass" if count <= BULLET_LIMIT else "fail",
            "bullet_length",
            f"Bullet {index} has {count}/{BULLET_LIMIT} Unicode code points.",
            bullet_index=index,
        )

    special = sorted({char for char in title if char in TITLE_SPECIAL_CHARACTERS})
    if special:
        add_check(
            checks,
            "warn",
            "title_special_characters",
            "Title contains project-restricted special character(s); document a brand/model exception or revise.",
            characters=special,
        )
    else:
        add_check(checks, "pass", "title_special_characters", "No project-restricted title special characters found.")

    title_tokens = text_tokens(title)
    repeated = sorted({token for token in title_tokens if title_tokens.count(token) > 2})
    if repeated:
        add_check(
            checks,
            "warn",
            "title_token_repeat",
            "Meaningful title token(s) occur more than twice; check whether an exception is justified.",
            tokens=repeated,
        )
    else:
        add_check(checks, "pass", "title_token_repeat", "No meaningful title token occurs more than twice.")

    overlap = sorted(set(title_tokens) & set(text_tokens(highlights)))
    if overlap:
        add_check(
            checks,
            "warn",
            "title_highlights_overlap",
            "Title and Item Highlights share meaningful token(s); confirm the overlap is needed for clarity.",
            tokens=overlap,
        )
    else:
        add_check(checks, "pass", "title_highlights_overlap", "No meaningful Title/Highlights token overlap found.")

    consumer_copy = "\n".join([title, highlights, *[str(bullet) for bullet in bullets], search_terms]).lower()
    blacklist_matches = sorted({term for term in blacklist_terms if term and term.lower() in consumer_copy})
    if blacklist_matches:
        add_check(
            checks,
            "fail",
            "blacklist_terms",
            "Configured blacklist term(s) appear in consumer copy or Search Terms.",
            matches=blacklist_matches,
        )
    else:
        add_check(checks, "pass", "blacklist_terms", "No configured blacklist terms found.")

    levels = {check["level"] for check in checks}
    status = "fail" if "fail" in levels else "warn" if "warn" in levels else "pass"
    return {"sku": sku_id, "status": status, "metrics": metrics, "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Listing copy from a JSON payload.")
    parser.add_argument("--input", required=True, help="Path to 07B_Listing校验输入.json")
    parser.add_argument("--output", required=True, help="Path to 07C_Listing校验结果.json")
    parser.add_argument("--strict-warnings", action="store_true", help="Return non-zero when warnings exist.")
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    skus = payload.get("skus")
    if not isinstance(skus, list) or not skus:
        raise ValueError("Input JSON must contain a non-empty 'skus' array.")
    blacklist_terms = payload.get("blacklist_terms", [])
    if not isinstance(blacklist_terms, list) or not all(isinstance(term, str) for term in blacklist_terms):
        raise ValueError("'blacklist_terms' must be an array of strings when present.")

    sku_results = [validate_sku(sku, blacklist_terms) for sku in skus]
    statuses = {result["status"] for result in sku_results}
    overall_status = "fail" if "fail" in statuses else "warn" if "warn" in statuses else "pass"
    result = {
        "schema_version": "1.0",
        "count_method": {
            "title_and_highlights": "Python Unicode code point count (len)",
            "search_terms": "UTF-8 byte count",
        },
        "limits": {
            "title": TITLE_LIMIT,
            "item_highlights": HIGHLIGHTS_LIMIT,
            "bullet": BULLET_LIMIT,
            "search_terms_utf8_bytes": ST_BYTES_LIMIT,
        },
        "status": overall_status,
        "sku_results": sku_results,
        "notes": [
            "This validator does not prove product facts, category eligibility, indexing, ranking, or conversion outcomes.",
            "Warnings require human explanation; failures must be repaired before the Skill reports listing_copy as complete.",
        ],
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{overall_status.upper()}: wrote {output}")
    if overall_status == "fail" or (args.strict_warnings and overall_status == "warn"):
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
