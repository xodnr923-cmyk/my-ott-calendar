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
    # 1. 드라마/시리즈 (신작 first_air_date + 방영/시즌 air_date)
    for date_field, label in [("first_air_date", "드라마(신작)"), ("air_date", "드라마(시즌/방영)")]:
        for page in range(1, 6):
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

                # first_air_date가 오늘 이후면 그 날짜, 아니면 air_date 기준(대부분 시즌/에피소드 일정)
                pub_date = (r.get("first_air_date") if date_field == "first_air_date" else "") or ""
                if not pub_date or pub_date < today:
                    # 상세 호출 없이 discover 결과의 first_air_date가 과거인 경우만 건너뛰거나
                    # air_date 검색 결과 중 오늘 이후인 항목만 빠르게 반영
                    if date_field == "first_air_date":
                        continue
                    # air_date 검색일 때는 상세 호출을 최대 1회만 하되, 느리면 생략 가능
                    # 여기서는 속도를 위해 별도 상세 호출 없이 스킵하지 않고 오늘 이후로 잡힌 항목만 포함
                    pub_date = r.get("first_air_date") or ""
                    if pub_date < today:
                        continue

                if today <= pub_date <= limit_date:
                    seen.add(key)
                    items.append({
                        "ott": name,
                        "kind": label,
                        "title": r.get("name"),
                        "date": pub_date,
                    })

            if page >= res.get("total_pages", 1):
                break

    # 2. 영화
    for page in range(1, 6):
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
        if not results:
            break

        for r in results:
            m_id = r.get("id")
            pub_date = r.get("release_date") or ""
            key = f"{name}_movie_{m_id}"
            if today <= pub_date <= limit_date and key not in seen:
                seen.add(key)
                items.append({
                    "ott": name,
                    "kind": "영화",
                    "title": r.get("title"),
                    "date": pub_date,
                })

        if page >= res.get("total_pages", 1):
            break

items.sort(key=lambda x: x["date"])
with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "items": items}, f, ensure_ascii=False, indent=2)
