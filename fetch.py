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

def pull(kind, endpoint, title_key, date_key, extra_params):
    for name, pid in OTTS.items():
        for page in range(1, 6):
            params = {
                "api_key": API_KEY,
                "language": "ko-KR",
                "watch_region": "KR",
                "with_watch_providers": pid,
                "page": page,
                **extra_params,
            }
            res = requests.get(f"{BASE}/discover/{endpoint}", params=params, timeout=10).json()
            results = res.get("results") or []
            if not results:
                break
            for r in results:
                date_val = r.get(date_key) or ""
                if date_val and (date_val < today or date_val > limit_date):
                    continue
                key = f"{name}_{endpoint}_{r.get('id')}"
                if key in seen:
                    continue
                seen.add(key)
                items.append({
                    "date": date_val or "미정",
                    "ott": name,
                    "kind": kind,
                    "title": (r.get(title_key) or "").strip(),
                })
            if page >= res.get("total_pages", 1):
                break

pull("드라마", "tv", "name", "first_air_date", {"sort_by": "popularity.desc"})
pull("드라마", "tv", "name", "air_date", {"air_date.gte": today, "air_date.lte": limit_date, "sort_by": "air_date.asc"})
pull("영화", "movie", "title", "release_date", {"release_date.gte": today, "release_date.lte": limit_date, "sort_by": "popularity.desc"})

items = [x for x in items if x["title"]]
items.sort(key=lambda x: (x["date"] == "미정", x["date"], x["ott"]))

with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "items": items}, f, ensure_ascii=False, indent=2)
