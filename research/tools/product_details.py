"""Fetch product detail pages from the 4 allowed shops and save plain-text extracts for auditing.

Usage: python product_details.py OUT_DIR URL [URL ...]
Writes OUT_DIR/<shop>__<slug>.txt containing: URL, title, price, stock/availability, full description text,
plus the list of '<number> mm'-like tokens found (helper for dimension extraction).
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(__file__))
from scrape_shops import _get  # noqa: E402


def _txt(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    return re.sub(r"\n\s*\n+", "\n", soup.get_text("\n", strip=True))


def detail(url: str) -> dict:
    host = urllib.parse.urlparse(url).netloc
    d = {"url": url, "title": None, "price_vnd": None, "stock": None, "desc": ""}
    if "dientutuyetnga" in host:
        # Haravan exposes product JSON at <url>.js
        try:
            j = json.loads(_get(url.rstrip("/") + ".js"))
            d["title"] = j.get("title")
            v = (j.get("variants") or [{}])[0]
            d["price_vnd"] = int(v.get("price", 0)) // 100 if v.get("price") else None
            d["stock"] = {"available": v.get("available"), "inventory_quantity": v.get("inventory_quantity")}
            d["desc"] = _txt(j.get("description") or "")
        except Exception as e:  # fall back to page text
            d["desc"] = _txt(_get(url))
            d["stock"] = f"json-fail: {e!r}"
    elif "icdayroi" in host:
        html = _get(url)
        soup = BeautifulSoup(html, "html.parser")
        og = soup.find("meta", property="og:title")
        h1 = soup.find("h1")
        d["title"] = og["content"] if og and og.get("content") else (h1.get_text(strip=True) if h1 else None)
        page = _txt(html)
        sid = re.search(r'numstock\?id="\s*\+\s*"(\d+)"', html)
        if sid:  # shop's own stock endpoint (same domain family: quanly.icdayroi.com)
            d["stock"] = "numstock: " + _txt(_get("https://quanly.icdayroi.com/numstock?id=" + sid.group(1)))[:60]
        else:
            d["stock"] = None
        desc = soup.select_one(".product-tab, #tab-1, .tab-content, .rte, .product-description")
        d["desc"] = _txt(str(desc)) if desc else page
        pm = re.search(r'"price"\s*:\s*"?(\d+)', html)
        d["price_vnd"] = int(pm.group(1)) if pm else None
    elif "linhkienthuduc" in host:
        html = _get(url)
        soup = BeautifulSoup(html, "html.parser")
        h1 = soup.find("h1")
        d["title"] = h1.get_text(strip=True) if h1 else None
        page = _txt(html)
        m = re.search(r"(Còn\s*\d+[^\n]*|Hết hàng)", page)
        d["stock"] = m.group(1) if m else None
        desc = soup.select_one("#tab-description, .woocommerce-Tabs-panel--description, .product-description, .entry-content")
        d["desc"] = _txt(str(desc)) if desc else page
        pm = re.search(r'"price"\s*:\s*"?(\d+)', html)
        d["price_vnd"] = int(pm.group(1)) if pm else None
    elif "thegioiic" in host:
        html = _get(url)
        flat = html.replace('\\"', '"')
        m = re.search(r'"name":"([^"]+)","description":(null|"(?:[^"\\]|\\.)*"),"unit":"[^"]*","slug":"' + re.escape(url.rsplit("/", 1)[-1]) + r'".*?"inventory":(-?\d+).*?"price":(\d+)', flat)
        if m:
            d["title"], d["stock"], d["price_vnd"] = m.group(1), int(m.group(3)), int(m.group(4))
        d["desc"] = _txt(html)
    d["mm_tokens"] = sorted(set(re.findall(r"\d+(?:[.,]\d+)?\s*(?:x|×|\*)\s*\d+(?:[.,]\d+)?(?:\s*(?:x|×|\*)\s*\d+(?:[.,]\d+)?)?\s*(?:mm|cm)", d["desc"], re.I)))
    return d


def main() -> None:
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    with ThreadPoolExecutor(max_workers=6) as ex:
        for d in ex.map(detail, sys.argv[2:]):
            host = urllib.parse.urlparse(d["url"]).netloc.replace("www.", "").split(".")[0]
            slug = d["url"].rstrip("/").rsplit("/", 1)[-1][:80]
            fn = os.path.join(out, f"{host}__{slug}.txt")
            with open(fn, "w", encoding="utf-8") as f:
                f.write(f"URL: {d['url']}\nTITLE: {d['title']}\nPRICE_VND: {d['price_vnd']}\nSTOCK: {d['stock']}\nMM_TOKENS: {d['mm_tokens']}\n---\n{d['desc']}\n")
            print(f"{host[:6]:6} | {str(d['price_vnd']):>8} | stock={str(d['stock'])[:40]:40} | {d['title']} | dims={d['mm_tokens'][:6]}")


if __name__ == "__main__":
    main()
