import json, os
from datetime import datetime, timedelta, timezone
import requests

API_KEY = os.environ["TMDB_API_KEY"]
BASE = "https://api.themoviedb.org/3"
OTTS = {"넷플릭스": 8, "티빙": 1883, "웨이브": 356, "쿠팡플레이": 1904}

now = datetime.now(timezone(timedelta(hours=9)))
today = now.strftime("%Y-%m-%d")
limit_date = "2027-06-30"

items, seen = [], set()

def add_item(ott, kind, title, date_val):
    title = (title or "").strip()
    if not title:
        return
    key = f"{ott}_{kind}_{title}_{date_val}"
    if key in seen:
        return
    seen.add(key)
    items.append({"date": date_val, "ott": ott, "kind": kind, "title": title})

# 1. 영화: upcoming 엔드포인트(한국/글로벌 개봉 예정) + discover
for page in range(1, 4):
    res = requests.get(
        f"{BASE}/movie/upcoming",
        params={"api_key": API_KEY, "language": "ko-KR", "region": "KR", "page": page},
        timeout=10,
    ).json()
    results = res.get("results") or []
    if not results:
        break
    for r in results:
        d = r.get("release_date") or ""
        if today <= d <= limit_date:
            add_item("OTT미정(영화)", "영화", r.get("title"), d)

# 2. OTT별 discover (watch_region 없이 provider만 먼저 시도, 비면 전체 예정작으로 폴백)
for name, pid in OTTS.items():
    for kind, endpoint, title_key, date_key in [
        ("드라마", "tv", "name", "first_air_date"),
        ("영화", "movie", "title", "release_date"),
    ]:
        got_any = False
        for use_region in (True, False):
            params = {
                "api_key": API_KEY,
                "language": "ko-KR",
                "with_watch_providers": pid,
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
                got_any = True
                for r in results:
                    d = r.get(date_key) or ""
                    if today <= d <= limit_date:
                        add_item(name, kind, r.get(title_key), d)
                break
        if got_any:
            continue

items.sort(key=lambda x: (x["date"], x["ott"], x["title"]))

with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "items": items}, f, ensure_ascii=False, indent=2)
