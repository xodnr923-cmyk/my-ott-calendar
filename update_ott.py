import os
import requests

TMDB_API_KEY = os.environ["TMDB_API_KEY"].strip()
NOTION_TOKEN = os.environ["NOTION_TOKEN"].strip()
NOTION_DB_ID = os.environ["NOTION_DB_ID"].strip()

PROVIDERS = {
    8: "넷플릭스",
    356: "웨이브",
    97: "티빙",
    1883: "쿠팡플레이",
}

NOTION_HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2025-09-03",
    "Content-Type": "application/json",
}


def resolve_data_source_id():
    clean_id = NOTION_DB_ID.replace("-", "")
    db_url = f"https://api.notion.com/v1/databases/{clean_id}"
    res = requests.get(db_url, headers=NOTION_HEADERS, timeout=20)
    res.raise_for_status()
    data = res.json()

    data_sources = data.get("data_sources", [])
    if data_sources:
        return data_sources[0]["id"]
    return clean_id


def get_existing_tmdb_ids(target_source_id):
    existing = set()
    search_url = "https://api.notion.com/v1/search"
    start_cursor = None
    normalized_db_id = NOTION_DB_ID.replace("-", "")
    normalized_source_id = target_source_id.replace("-", "")

    while True:
        payload = {
            "filter": {"value": "page", "property": "object"},
            "page_size": 100,
        }
        if start_cursor:
            payload["start_cursor"] = start_cursor
        res = requests.post(search_url, headers=NOTION_HEADERS, json=payload, timeout=20)
        res.raise_for_status()
        data = res.json()

        for page in data.get("results", []):
            parent = page.get("parent", {})
            parent_id = (
                parent.get("data_source_id")
                or parent.get("database_id")
                or ""
            ).replace("-", "")
            if parent_id in {normalized_db_id, normalized_source_id}:
                props = page.get("properties", {})
                tmdb_prop = props.get("TMDB_ID", {}).get("rich_text", [])
                if tmdb_prop:
                    existing.add(tmdb_prop[0].get("plain_text", "").strip())

        if not data.get("has_more"):
            break
        start_cursor = data.get("next_cursor")

    return existing


def fetch_releases(media_type, provider_id):
    url = f"https://api.themoviedb.org/3/discover/{media_type}"
    params = {
        "api_key": TMDB_API_KEY,
        "language": "ko-KR",
        "watch_region": "KR",
        "with_watch_providers": str(provider_id),
        "sort_by": "popularity.desc" if media_type == "tv" else "primary_release_date.desc",
    }
    res = requests.get(url, params=params, timeout=20)
    res.raise_for_status()
    return res.json().get("results", [])[:15]


def add_to_notion(data_source_id, title, release_date, platform, tmdb_id):
    url = "https://api.notion.com/v1/pages"
    properties = {
        "작품명": {"title": [{"text": {"content": title}}]},
        "플랫폼": {"select": {"name": platform}},
        "TMDB_ID": {"rich_text": [{"text": {"content": str(tmdb_id)}}]},
    }
    if release_date:
        properties["공개일"] = {"date": {"start": release_date}}

    payload = {
        "parent": {"data_source_id": data_source_id},
        "properties": properties,
    }
    res = requests.post(url, headers=NOTION_HEADERS, json=payload, timeout=20)
    res.raise_for_status()


def main():
    data_source_id = resolve_data_source_id()
    existing_ids = get_existing_tmdb_ids(data_source_id)
    added_count = 0

    for provider_id, platform_name in PROVIDERS.items():
        for media_type, date_key, title_key in [
            ("movie", "release_date", "title"),
            ("tv", "first_air_date", "name"),
        ]:
            items = fetch_releases(media_type, provider_id)
            for item in items:
                unique_id = f"{media_type}_{item['id']}"
                if unique_id in existing_ids:
                    continue
                title = item.get(title_key) or item.get("original_title") or item.get("original_name")
                release_date = item.get(date_key)
                if not title:
                    continue
                add_to_notion(data_source_id, title, release_date, platform_name, unique_id)
                existing_ids.add(unique_id)
                added_count += 1
                print(f"[추가됨] [{platform_name}] {title} ({release_date or '날짜미정'})")

    print(f"총 {added_count}개 항목 추가 완료")


if __name__ == "__main__":
    main()
