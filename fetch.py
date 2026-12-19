import json, os, re
from datetime import datetime, timedelta, timezone
import requests

API_KEY = os.environ["TMDB_API_KEY"]
BASE = "https://api.themoviedb.org/3"

# 겹칠 때 '웨이브'가 최우선으로 남도록 순서 배치
OTTS = [
    ("웨이브", 356),
    ("넷플릭스", 8),
    ("티빙", 1883),
    ("쿠팡플레이", 1904),
]

COUNTRY_LABEL = {"KR": "한국", "US": "미국", "JP": "일본"}
LANG_LABEL = {"ko": "한국", "en": "미국", "ja": "일본"}
EXCLUDED_TV_GENRES = "10763,10764,10767,10762,99"  # 뉴스, 리얼리티, 토크, 비누극, 다큐
NON_WORK_RE = re.compile(r"(시상식|表彰式|授賞式|超速報|특보|메이킹|비하인드|예고|리뷰|하이라이트)", re.I)

now = datetime.now(timezone(timedelta(hours=9)))
today = now.strftime("%Y-%m-%d")
limit_date = "2027-06-30"

items = []
seen_works = set()  # (kind, country, normalized_title, date) -> 겹치면 웨이브 우선

def norm_title(title: str) -> str:
    return re.sub(r"\s+", "", (title or "").strip().lower())

def detect_country(r, endpoint):
    if endpoint == "tv":
        for c in (r.get("origin_country") or []):
            if c in COUNTRY_LABEL:
                return COUNTRY_LABEL[c]
    lang = (r.get("original_language") or "").lower()
    if lang in LANG_LABEL:
        return LANG_LABEL[lang]
    return None

def is_allowed(country, kind, title):
    if not country or not title:
        return False
    if NON_WORK_RE.search(title):
        return False
    if country == "한국":
        return kind in ("드라마", "영화")
    if country in ("미국", "일본"):
        return kind == "영화"
    return False

for ott_name, pid in OTTS:
    targets = [
        ("드라마", "tv", "name", "first_air_date"),
        ("영화", "movie", "title", "release_date"),
    ]
    for kind, endpoint, title_key, date_key in targets:
        # 넷플릭스 등 글로벌 카탈로그는 1페이지가 필터에 걸러질 수 있어 최대 5페이지 탐색
        for use_region in (True, False):
            for page in range(1, 6):
                params = {
                    "api_key": API_KEY,
                    "language": "ko-KR",
                    "with_watch_providers": pid,
                    "with_origin_country": "KR|US|JP",
                    f"{date_key}.gte": today,
                    f"{date_key}.lte": limit_date,
                    "sort_by": f"{date_key}.asc",
                    "page": page,
                }
                if endpoint == "tv":
                    params["without_genres"] = EXCLUDED_TV_GENRES
                if use_region:
                    params["watch_region"] = "KR"

                res = requests.get(f"{BASE}/discover/{endpoint}", params=params, timeout=10).json()
                results = res.get("results") or []
                if not results:
                    break

                for r in results:
                    date_val = r.get(date_key) or ""
                    if not (today <= date_val <= limit_date):
                        continue

                    title = (r.get(title_key) or "").strip()
                    country = detect_country(r, endpoint)
                    if not is_allowed(country, kind, title):
                        continue

                    work_key = (kind, country, norm_title(title), date_val)
                    if work_key in seen_works:
                        continue
                    seen_works.add(work_key)

                    items.append({
                        "date": date_val,
                        "country": country,
                        "ott": ott_name,
                        "kind": kind,
                        "title": title,
                    })

                if page >= res.get("total_pages", 1):
                    break

items.sort(key=lambda x: (x["date"], x["country"], x["ott"], x["title"]))

with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"updated": now.strftime("%Y-%m-%d %H:%M KST"), "items": items}, f, ensure_ascii=False, indent=2)
