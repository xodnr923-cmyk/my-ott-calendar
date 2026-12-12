import os, json, requests
from datetime import datetime, timedelta, timezone

API_KEY = os.environ["TMDB_API_KEY"]
BASE = "https://api.themoviedb.org/3"
OTTS = {"넷플릭스": 8, "티빙": 1883, "웨이브": 356, "쿠팡플레이": 1904}

now = datetime.now(timezone(timedelta(hours=9)))
today = now.strftime("%Y-%m-%d")
limit_date = "2027-06-30"

items = []
seen = set()

for name, pid in OTTS.items():
    # 1. 드라마/시리즈: 신작(first_air_date) + 차기 시즌(air_date)
    for date_field, label in [("first_air_date", "드라마(신작)"), ("air_date", "드라마(차기시즌/방영)")]:
        page = 1
        while True:
            res = requests.get(
                f"{BASE}/discover/tv",
                params={
                    "api_key": API_KEY,
                    "language": "ko-KR",
                    "watch_region": "KR",
                    "with_watch_providers": pid,
                    f"{date_field}.gte": today,
                    f"{date_field}.lte": limit_date,
                    "sort_by": f"{date_field}.asc",
                    "page": page,
                },
                timeout=10,
            ).json()

            results = res.get("results", [])
            if not results:
                break

            for r in results:
                tv_id = r.get("id")
                key = f"{name}_tv_{tv_id}"
                if key in seen:
                    continue

                pub_date = r.get("first_air_date") or ""
                if pub_date < today:
                    detail = requests.get(
                        f"{BASE}/tv/{tv_id}",
                        params={"api_key": API_KEY, "language": "ko-KR"},
                        timeout=8,
                    ).json()
                    next_ep = detail.get("next_episode_to_air")
                    if next_ep and today <= next_ep.get("air_date", "") <= limit_date:
                        pub_date = next_ep["air_date"]
                        s_num = next_ep.get("season_number", "")
                        kind_text = f"드라마(시즌{s_num})" if s_num else label
                    else:
                        continue
                else:
                    kind_text = label

                if today <= pub_date <= limit_date:
                    seen.add(key)
                    items.append({
                        "ott": name,
                        "kind": kind_text,
                        "title": r.get("name"),
                        "date": pub_date,
                    })

            if page >= res.get("total_pages", 1) or page >= 20:
                break
            page += 1

    # 2. 영화: 오늘 ~ 2027-06-30 개봉/공개 예정작
    page = 1
    while True:
        res = requests.get(
            f"{BASE}/discover/movie",
            params={
                "api_key": API_KEY,
                "language": "ko-KR",
                "watch_region": "KR",
                "with_watch_providers": pid,
                "release_date.gte": today,
                "release_date.lte": limit_date,
                "sort_by": "release_date.asc",
                "page": page,
            },
            timeout=10,
        ).json()

        results = res.get("results", [])
