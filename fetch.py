import json, os
from datetime import datetime, timedelta, timezone
import requests

API_KEY = os.environ["TMDB_API_KEY"]
BASE = "https://api.themoviedb.org/3"
OTTS = {"넷플릭스": 8, "티빙": 1883, "웨이브": 356, "쿠팡플레이": 1904}
TARGET_COUNTRIES = {"KR", "US", "JP"}
TARGET_LANGS = {"ko", "en", "ja"}
COUNTRY_LABEL = {"KR": "한국", "US": "미국", "JP": "일본"}
LANG_LABEL = {"ko": "한국", "en": "미국", "ja": "일본"}

now = datetime.now(timezone(timedelta(hours=9)))
today = now.strftime("%Y-%m-%d")
limit_date = "2027-06-30"

items, seen = [], set()

def detect_country(r):
    origins = r.get("origin_country") or []
    for c in origins:
        if c in TARGET_COUNTRIES:
            return COUNTRY_LABEL[c]
    lang = r.get("original_language") or ""
    if lang in TARGET_LANGS:
        return LANG_LABEL[lang]
    return None

def add_item(ott, country, kind, title, date_val):
    title = (title or "").strip()
    if not title or not country:
        return
    key = f"{ott}_{kind}_{title}_{date_val}"
    if key in seen:
        return
    seen.add(key)
    items.append({
        "date": date_val,
        "country": country,
        "ott": ott,
        "kind": kind,
        "title": title,
    })

# 1. OTT별 discover (한국·미국·일본 제작 작품만)
for name, pid in OTTS.items():
    for kind, endpoint, title_key, date_key in [
        ("드라마", "tv", "name", "first_air_date"),
        ("영화", "movie", "title", "release_date"),
    ]:
        for use_region in (True, False):
            params = {
                "api_key": API_KEY,
                "language": "ko-KR",
                "with_watch_providers": pid,
                "with_origin_country": "KR|US|JP",
                f"{date_key}.gte": today,
                f"{date_key}.lte": limit_date,
                "sort_by": f"{date_key}.asc",
                "page": 1,
            }
            if use_region:
                params["watch_region"] = "KR"

            res = requests.get(f"{BASE}/discover/{endpoint}", params=params, timeout=10).json()
            results = res.get("results") or []
            if results:
                for r in results:
                    d = r.get(date_key) or ""
                    if today <= d <= limit_date:
                        add_item(name, detect_country(r), kind, r.get(title_key), d)
                break

items.sort(key=lambda x: (x["date"], x["country"], x["ott"], x["title"]))

with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "items": items}, f, ensure_ascii=False, indent=2)
