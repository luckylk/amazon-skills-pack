#!/usr/bin/env python3
"""Local 1688 offer MCP (optional add-on).

Codex Browser Use blacklists 1688.com. This stdio server opens its own
Chromium, keeps login in ./pw_user_data, and writes HTML/JSON to disk.
Callers should pass offer_id digits only so Codex never has to open a 1688 URL.
"""

from __future__ import annotations

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
DETAIL_SRC_RE = re.compile(
    r"""(?:src|data-src|data-lazyload)\s*=\s*\\?["']([^"'\\]+)""",
    re.IGNORECASE,
)
DETAIL_BARE_RE = re.compile(
    r"https?://[^\"'\\\s>]+\.(?:jpg|jpeg|png|webp)",
    re.IGNORECASE,
)

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent
USER_DATA = ROOT / "pw_user_data"
DEFAULT_OUT = ROOT / "dumps"

mcp = FastMCP("1688_scraper")

_playwright = None
_context = None
_browser_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="1688-playwright")


def _ok(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _normalize_offer(offer_id: str = "", url: str = "") -> tuple[str, str] | tuple[None, str]:
    raw = (offer_id or "").strip() or (url or "").strip()
    if not raw:
        return None, "missing_offer"
    digits = re.search(r"(\d{8,})", raw)
    if not digits:
        return None, "invalid_offer"
    oid = digits.group(1)
    return oid, f"https://detail.1688.com/offer/{oid}.html"


def _ensure_browser():
    global _playwright, _context
    from playwright.sync_api import sync_playwright

    if _context is not None:
        try:
            _ = _context.pages
            return _context
        except Exception:
            _context = None
            if _playwright is not None:
                try:
                    _playwright.stop()
                except Exception:
                    pass
                _playwright = None

    USER_DATA.mkdir(parents=True, exist_ok=True)
    _playwright = sync_playwright().start()
    _context = _playwright.chromium.launch_persistent_context(
        user_data_dir=str(USER_DATA),
        headless=False,
        viewport={"width": 1440, "height": 960},
        locale="zh-CN",
        args=[
            "--disable-blink-features=AutomationControlled",
            "--disable-infobars",
        ],
    )
    return _context


def _page_status(page) -> str:
    href = (page.url or "").lower()
    title = ""
    try:
        title = page.title() or ""
    except Exception:
        pass
    html_head = ""
    try:
        html_head = page.content()[:4000]
    except Exception:
        pass
    blob = f"{href}\n{title}\n{html_head}"
    if "_____tmd_____/punish" in blob or "punish" in href:
        return "punish"
    if "login.1688.com" in href or "login.taobao.com" in href or "passport.alibaba.com" in href:
        return "login"
    if any(k in blob for k in ("滑块", "安全验证", "请完成验证", "验证码拦截")):
        return "verification"
    if "detail.1688.com/offer" in href:
        return "offer"
    return "other"


def _extract_context(page) -> Any:
    return page.evaluate(
        """() => {
            try {
                if (window.context && window.context.result) {
                    return window.context.result.data || window.context.result;
                }
            } catch (e) {}
            return null;
        }"""
    )


def _pick(data: Any, path: list[str], default=None):
    cur = data
    for key in path:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def _summarize(offer_id: str, data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {"offer_id": offer_id, "has_context": False}
    gallery = _pick(data, ["gallery", "fields"], {}) or {}
    price = _pick(data, ["mainPrice", "fields", "finalPriceModel", "tradeWithoutPromotion"], {}) or {}
    title_fields = _pick(data, ["productTitle", "fields"], {}) or {}
    shop = _pick(title_fields, ["shopInfo"], {}) or {}
    temp = _pick(data, ["Root", "fields", "dataJson", "tempModel"], {}) or {}
    sku_model = _pick(data, ["Root", "fields", "dataJson", "skuModel"], {}) or {}
    sku_map = sku_model.get("skuInfoMap") if isinstance(sku_model, dict) else {}
    imgs = gallery.get("offerImgList") or gallery.get("mainImage") or []
    return {
        "offer_id": offer_id,
        "has_context": True,
        "title": gallery.get("subject") or title_fields.get("subject") or "",
        "price_display": price.get("offerPriceDisplay"),
        "min_price": price.get("offerMinPrice"),
        "max_price": price.get("offerMaxPrice"),
        "begin_amount": price.get("offerBeginAmount"),
        "company": temp.get("companyName") or shop.get("companyName"),
        "seller": temp.get("sellerLoginId"),
        "sale_num": title_fields.get("saleNum") or temp.get("saledCount"),
        "sku_count": len(sku_map) if isinstance(sku_map, dict) else 0,
        "image_count": len(imgs) if isinstance(imgs, list) else 0,
        "location": _pick(data, ["shippingServices", "fields", "location"]),
        "detail_url": _pick(data, ["description", "fields", "detailUrl"]),
    }


def _abs_url(url: str) -> str:
    url = (url or "").strip()
    if url.startswith("//"):
        return "https:" + url
    return url


def _http_get(url: str, timeout: int = 30) -> bytes:
    req = Request(
        url,
        headers={"User-Agent": UA, "Referer": "https://detail.1688.com/"},
    )
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _extract_detail_images(html: str) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    raw_hits = DETAIL_SRC_RE.findall(html or "") or DETAIL_BARE_RE.findall(html or "")
    for raw in raw_hits:
        url = _abs_url(raw.replace("\\/", "/"))
        if not url.startswith("http"):
            continue
        low = url.lower()
        if not any(low.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp")):
            continue
        if any(skip in low for skip in ("tbvideo", "/tps/", "spaceball")):
            continue
        if url in seen:
            continue
        seen.add(url)
        urls.append(url)
    return urls


def _resolve_detail_html(data: Any, save_dir: Path | None = None) -> tuple[str, list[str], str]:
    """Fetch description.fields.detailUrl and return (html, image_urls, path_or_empty)."""
    detail_url = _pick(data, ["description", "fields", "detailUrl"]) or ""
    if not isinstance(detail_url, str) or not detail_url.startswith("http"):
        return "", [], ""
    dest = (save_dir / "1688_detail.html") if save_dir else None
    html = ""
    if dest and dest.exists() and dest.stat().st_size > 20:
        html = dest.read_text(encoding="utf-8", errors="replace")
    else:
        try:
            html = _http_get(detail_url).decode("utf-8", errors="replace")
        except Exception:
            return "", [], ""
        if dest:
            dest.write_text(html, encoding="utf-8")
    imgs = _extract_detail_images(html)
    if dest:
        (save_dir / "1688_detail_images.json").write_text(
            json.dumps({"detail_url": detail_url, "count": len(imgs), "urls": imgs}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return html, imgs, str(dest) if dest else ""


def _collect_media_urls(data: Any, detail_urls: list[str] | None = None) -> list[dict[str, str]]:
    urls: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(url: str, role: str) -> None:
        url = _abs_url(url)
        if not url or not isinstance(url, str):
            return
        if not url.startswith("http"):
            return
        if url in seen:
            return
        seen.add(url)
        urls.append({"url": url, "role": role})

    if not isinstance(data, dict):
        return urls
    gallery = _pick(data, ["gallery", "fields"], {}) or {}
    for u in gallery.get("mainImage") or []:
        add(u, "main")
    for u in gallery.get("offerImgList") or []:
        add(u, "gallery")
    video = gallery.get("video") or {}
    if isinstance(video, dict):
        add(video.get("videoUrl") or "", "video")
        add(video.get("coverUrl") or "", "video_cover")
    sku_model = _pick(data, ["Root", "fields", "dataJson", "skuModel"], {}) or {}
    sku_map = sku_model.get("skuInfoMap") if isinstance(sku_model, dict) else {}
    if isinstance(sku_map, dict):
        for sku in sku_map.values():
            if isinstance(sku, dict):
                add(sku.get("specImage") or sku.get("imageUrl") or "", "sku")
    for u in detail_urls or []:
        add(u, "detail")
    return urls


@mcp.tool()
def ping() -> str:
    """Check that the local 1688 MCP process is alive. Does not open any website."""
    return _ok({"ok": True, "server": "1688_scraper", "user_data": str(USER_DATA)})


@mcp.tool()
def login_1688(wait_seconds: int = 0) -> str:
    """Open the 1688 login window using the MCP's own Chromium (not Codex Browser Use).

    If wait_seconds > 0, poll until login leaves the login page (max 180).
    Prefer wait_seconds=0: user logs in the popped window, then call get_offer.
    """
    return _browser_executor.submit(_login_1688_impl, wait_seconds).result()


def _login_1688_impl(wait_seconds: int = 0) -> str:
    """Run all Sync Playwright work on its dedicated owner thread."""
    wait_seconds = max(0, min(int(wait_seconds or 0), 180))
    context = _ensure_browser()
    page = context.pages[0] if context.pages else context.new_page()
    page.goto("https://login.1688.com/", wait_until="domcontentloaded", timeout=45000)
    status = _page_status(page)
    if wait_seconds:
        deadline = time.time() + wait_seconds
        while time.time() < deadline:
            status = _page_status(page)
            if status not in {"login", "verification"}:
                break
            time.sleep(2)
            try:
                page.reload(wait_until="domcontentloaded", timeout=20000)
            except Exception:
                pass
        status = _page_status(page)
    return _ok(
        {
            "status": status,
            "current_url_host": urlparse(page.url).netloc,
            "hint": "If status is login/verification, finish scan/slider in the Chromium window, then call get_offer.",
        }
    )


@mcp.tool()
def get_offer(offer_id: str, save_dir: str = "", wait_login_seconds: int = 0) -> str:
    """Open a 1688 offer by numeric id, dump window.context JSON + HTML.

    offer_id: digits only, e.g. 828851649557. Do not pass a full URL if you can avoid it.
    save_dir: folder to write 1688_source.html and 1688_source.json. Empty = MCP dumps/.
    wait_login_seconds: if the page is a login wall, wait this many seconds (0-180).
    """
    return _browser_executor.submit(
        _get_offer_impl, offer_id, save_dir, wait_login_seconds
    ).result()


def _get_offer_impl(offer_id: str, save_dir: str = "", wait_login_seconds: int = 0) -> str:
    """Run all Sync Playwright work on its dedicated owner thread."""
    oid, target = _normalize_offer(offer_id=offer_id)
    if oid is None:
        return _ok({"ok": False, "error": target})

    out_dir = Path(save_dir).expanduser() if save_dir else (DEFAULT_OUT / oid)
    out_dir.mkdir(parents=True, exist_ok=True)

    context = _ensure_browser()
    page = context.pages[0] if context.pages else context.new_page()
    page.goto(target, wait_until="domcontentloaded", timeout=45000)
    time.sleep(3)
    status = _page_status(page)

    wait_login_seconds = max(0, min(int(wait_login_seconds or 0), 180))
    if status in {"login", "verification"} and wait_login_seconds:
        deadline = time.time() + wait_login_seconds
        while time.time() < deadline:
            status = _page_status(page)
            if status not in {"login", "verification"}:
                break
            time.sleep(2)
        if "detail.1688.com/offer" not in (page.url or ""):
            page.goto(target, wait_until="domcontentloaded", timeout=45000)
            time.sleep(3)
        status = _page_status(page)

    if status == "punish":
        return _ok(
            {
                "ok": False,
                "error": "risk_control_punish",
                "offer_id": oid,
                "hint": "Stop. Do not retry this offer in the same browser. Login later in a fresh window.",
            }
        )
    if status in {"login", "verification"}:
        return _ok(
            {
                "ok": False,
                "error": "auth_required",
                "offer_id": oid,
                "page_status": status,
                "hint": "Complete login/slider in the MCP Chromium window, then call get_offer again.",
            }
        )

    try:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
        time.sleep(1.2)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1.5)
    except Exception:
        pass

    data = _extract_context(page)
    html = page.content()
    html_path = out_dir / "1688_source.html"
    json_path = out_dir / "1688_source.json"
    html_path.write_text(html, encoding="utf-8")
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    if not data:
        return _ok(
            {
                "ok": False,
                "error": "empty_context",
                "offer_id": oid,
                "page_status": status,
                "html_path": str(html_path),
                "html_bytes": html_path.stat().st_size,
                "hint": "HTML saved. If it is a login/punish page, login and retry once only.",
            }
        )

    _, detail_imgs, detail_html_path = _resolve_detail_html(data, out_dir)
    summary = _summarize(oid, data)
    summary.update(
        {
            "ok": True,
            "page_status": status,
            "html_path": str(html_path),
            "json_path": str(json_path),
            "detail_html_path": detail_html_path,
            "html_bytes": html_path.stat().st_size,
            "json_bytes": json_path.stat().st_size,
            "detail_image_count": len(detail_imgs),
            "media_candidates": len(_collect_media_urls(data, detail_imgs)),
        }
    )
    return _ok(summary)


def _dest_for(out: Path, role: str, counters: dict[str, int], url: str) -> Path:
    ext = ".mp4" if "mp4" in url.lower() or role == "video" else ".jpg"
    if role in {"main", "gallery"}:
        counters["main"] += 1
        (out / "主图").mkdir(parents=True, exist_ok=True)
        return out / "主图" / f"main_{counters['main']:02d}{ext}"
    if role == "sku":
        counters["sku"] += 1
        (out / "SKU图").mkdir(parents=True, exist_ok=True)
        return out / "SKU图" / f"sku_{counters['sku']:02d}{ext}"
    if role == "video":
        return out / f"product_video{ext}"
    if role == "video_cover":
        (out / "视频封面").mkdir(parents=True, exist_ok=True)
        return out / "视频封面" / f"cover{ext}"
    counters["detail"] += 1
    (out / "详情图").mkdir(parents=True, exist_ok=True)
    return out / "详情图" / f"detail_{counters['detail']:02d}{ext}"


@mcp.tool()
def download_media(json_path: str, save_dir: str, max_files: int = 80) -> str:
    """Download offer media. Also fetches description.fields.detailUrl for real 详情图.

    Roles: main/gallery → 主图/; sku → SKU图/; detail → 详情图/;
    video → product_video.mp4; video_cover → 视频封面/cover.jpg (not 详情图).
    """
    src = Path(json_path).expanduser()
    if not src.exists():
        return _ok({"ok": False, "error": "json_not_found", "json_path": str(src)})
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except Exception as exc:
        return _ok({"ok": False, "error": f"json_parse: {exc}"})

    out = Path(save_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    _, detail_imgs, detail_html_path = _resolve_detail_html(data, src.parent)
    items = _collect_media_urls(data, detail_imgs)
    cap = max(1, min(int(max_files or 80), 120))
    if len(items) > cap:
        preferred = [i for i in items if i["role"] in {"main", "detail", "video", "video_cover"}]
        rest = [i for i in items if i["role"] not in {"main", "detail", "video", "video_cover"}]
        items = (preferred + rest)[:cap]
    saved = []
    failed = []
    counters = {"main": 0, "sku": 0, "detail": 0}
    for item in items:
        url = item["url"]
        role = item["role"]
        dest = _dest_for(out, role, counters, url)
        try:
            dest.write_bytes(_http_get(url))
            saved.append({"role": role, "path": str(dest), "bytes": dest.stat().st_size})
        except Exception as exc:
            failed.append({"role": role, "url": url, "error": str(exc)})
    return _ok(
        {
            "ok": True,
            "saved": len(saved),
            "failed": len(failed),
            "detail_html_path": detail_html_path,
            "detail_image_count": len(detail_imgs),
            "items": saved,
            "errors": failed[:8],
        }
    )


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    mcp.run()
