import os, json, requests
from datetime import datetime, timedelta, timezone

API_KEY = os.environ["TMDB_API_KEY"]
BASE = "https://api.themoviedb.org/3"
OTTS = {"넷플릭스": 8, "티빙": 1883, "웨이브": 356, "쿠팡플레이": 1904}

now = datetime.now(timezone(timedelta(hours=9)))
today = now.strftime("%Y-%m-%d")
end = (now + timedelta(days=60)).strftime("%Y-%m-%d")

items = []
for name, pid in OTTS.items():
    for kind, endpoint, title_key, date_key in [
        ("드라마/시리즈", "tv", "name", "first_air_date"),
        ("영화", "movie", "title", "release_date"),
    ]:
        res = requests.get(
            f"{BASE}/discover/{endpoint}",
            params={
                "api_key": API_KEY,
                "language": "ko-KR",
                "watch_region": "KR",
                "with_watch_providers": pid,
                f"{date_key}.gte": today,
                f"{date_key}.lte": end,
                "sort_by": f"{date_key}.asc",
            },
            timeout=10,
        ).json()
        for r in res.get("results", []):
            pub_date = r.get(date_key) or ""
            if pub_date >= today:
                items.append({
                    "ott": name,
                    "kind": kind,
                    "title": r.get(title_key),
                    "date": pub_date,
                })

items.sort(key=lambda x: x["date"])
with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "items": items}, f, ensure_ascii=False, indent=2)
