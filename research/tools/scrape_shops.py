"""Search the 4 allowed Vietnamese shops and dump product hits (name, url, price, stock) to JSON.

Usage:
    python scrape_shops.py OUT.json "keyword 1" "keyword 2" ...
    python scrape_shops.py --page OUT_DIR URL [URL ...]   # save raw product pages for detail parsing

Only these hosts are queried:
    thegioiic.com, icdayroi.com, dientutuyetnga.com, linhkienthuduc.com
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
S = requests.Session()
S.headers["User-Agent"] = UA
TIMEOUT = 30


def _get(url: str) -> str:
    for attempt in range(3):
        try:
            r = S.get(url, timeout=TIMEOUT)
            r.encoding = "utf-8"
            return r.text
        except requests.RequestException:
            time.sleep(1.5 * (attempt + 1))
    return ""


def _price(txt: str) -> int | None:
    m = re.search(r"(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(?:₫|đ|VND)", txt)
    if not m:
        return None
    return int(re.sub(r"[.,]", "", m.group(1)))


# ---------------------------------------------------------------- thegioiic (Next.js RSC payload)
def search_tgic(q: str) -> list[dict]:
    html = _get("https://www.thegioiic.com/tim-kiem?q=" + urllib.parse.quote(q))
    flat = html.replace('\\"', '"')
    out, seen = [], set()
    for m in re.finditer(r'"product":\{"id":(\d+),"name":"(.*?)",.*?"slug":"([^"]+)".*?"inventory":(-?\d+).*?"desc_small":"(.*?)".*?"price":(\d+)', flat):
        pid, name, slug, inv, desc, price = m.groups()
        if pid in seen:
            continue
        seen.add(pid)
        out.append({"shop": "thegioiic", "name": name, "url": f"https://www.thegioiic.com/{slug}",
                    "price_vnd": int(price), "stock": int(inv), "desc": desc})
    return out


# ---------------------------------------------------------------- icdayroi (Sapo/Bizweb)
def search_icdr(q: str) -> list[dict]:
    soup = BeautifulSoup(_get("https://icdayroi.com/search?q=" + urllib.parse.quote(q)), "html.parser")
    out = []
    for card in soup.select("div.item-inner"):
        a = card.select_one("h3.item-title a")
        if not a:
            continue
        out.append({"shop": "icdayroi", "name": a.get_text(strip=True),
                    "url": "https://icdayroi.com" + a["href"],
                    "price_vnd": _price(card.select_one(".item-price").get_text(" ", strip=True)) if card.select_one(".item-price") else None,
                    "stock": None})
    return out


# ---------------------------------------------------------------- dientutuyetnga (Haravan)
def search_dttn(q: str) -> list[dict]:
    soup = BeautifulSoup(_get("https://dientutuyetnga.com/search?q=" + urllib.parse.quote(q)), "html.parser")
    out = []
    for card in soup.select("div.product-item"):
        a = card.select_one(".ProductDetails a")
        if not a:
            continue
        sp = card.select_one(".special-price") or card.select_one(".ProductPrice")
        out.append({"shop": "dientutuyetnga", "name": a.get_text(" ", strip=True),
                    "url": "https://dientutuyetnga.com" + a["href"],
                    "price_vnd": _price(sp.get_text(" ", strip=True)) if sp else None,
                    "stock": None})
    return out


# ---------------------------------------------------------------- linhkienthuduc (WordPress custom)
def search_lktd(q: str) -> list[dict]:
    soup = BeautifulSoup(_get("https://linhkienthuduc.com/search/?q=" + urllib.parse.quote(q)), "html.parser")
    out = []
    for card in soup.select("div.xl-card-p"):
        a = card.select_one("a.xl-prod-name")
        if not a:
            continue
        st = card.select_one(".xl-state")
        st_txt = st.get_text(" ", strip=True) if st else ""
        m = re.search(r"Còn\s*(\d+)", st_txt)
        out.append({"shop": "linhkienthuduc", "name": a.get_text(" ", strip=True), "url": a["href"],
                    "price_vnd": _price(card.select_one(".xl-prod-price").get_text(" ", strip=True)) if card.select_one(".xl-prod-price") else None,
                    "stock": int(m.group(1)) if m else (0 if "Hết" in st_txt else None)})
    return out


SHOPS = [search_tgic, search_icdr, search_dttn, search_lktd]


def search_all(q: str) -> dict:
    res = {}
    for fn in SHOPS:
        try:
            res[fn.__name__.replace("search_", "")] = fn(q)
        except Exception as e:  # keep going on parser errors, record them
            res[fn.__name__.replace("search_", "")] = [{"error": repr(e)}]
    return res


def main() -> None:
    if sys.argv[1] == "--page":
        outdir = sys.argv[2]
        import hashlib, os
        os.makedirs(outdir, exist_ok=True)
        for url in sys.argv[3:]:
            fn = os.path.join(outdir, hashlib.md5(url.encode()).hexdigest()[:10] + ".html")
            with open(fn, "w", encoding="utf-8") as f:
                f.write(_get(url))
            print(fn, url)
        return
    out_path, queries = sys.argv[1], sys.argv[2:]
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = dict(zip(queries, ex.map(search_all, queries)))
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    for q, shops in results.items():
        n = {k: len(v) for k, v in shops.items()}
        print(f"{q!r}: {n}")


if __name__ == "__main__":
    main()
