from dataclasses import dataclass

import requests


ALL_TITLES_URL = "https://jumpg-webapi.tokyo-cdn.com/api/title_list/allV2"
TITLE_DETAIL_URL = "https://jumpg-webapi.tokyo-cdn.com/api/title_detailV3"
DEFAULT_TIMEOUT = 20


@dataclass(frozen=True)
class CatalogTitle:
    title_id: int
    name: str
    author: str


class MangaPlusCatalog:
    def __init__(self, logger):
        self.logger = logger
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:72.0) "
                    "Gecko/20100101 Firefox/72.0"
                )
            }
        )
        self._all_titles = None
        self._eligibility_cache = {}

    def _get_json(self, url, params):
        response = self.session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        response.raise_for_status()
        return response.json()

    def load_all_titles(self):
        if self._all_titles is not None:
            return self._all_titles

        payload = self._get_json(ALL_TITLES_URL, {"format": "json"})
        groups = payload.get("success", {}).get("allTitlesViewV2", {}).get("AllTitlesGroup", [])
        titles_by_id = {}

        for group in groups:
            for title in group.get("titles", []):
                language = (title.get("language") or "ENGLISH").upper()
                if language != "ENGLISH":
                    continue

                title_id = int(title["titleId"])
                titles_by_id[title_id] = CatalogTitle(
                    title_id=title_id,
                    name=title["name"].strip(),
                    author=title.get("author", "").strip(),
                )

        self._all_titles = sorted(titles_by_id.values(), key=lambda item: item.name.casefold())
        return self._all_titles

    def get_title_by_id(self, title_id):
        normalized = str(title_id).strip()
        if not normalized.isdigit():
            raise ValueError("Manga title ID must be numeric")

        target_id = int(normalized)
        for title in self.load_all_titles():
            if title.title_id == target_id:
                return title

        raise ValueError(f"MangaPlus title ID {target_id} was not found")

    def latest_chapter_downloadable(self, title_id):
        cached = self._eligibility_cache.get(title_id)
        if cached is not None:
            return cached

        payload = self._get_json(TITLE_DETAIL_URL, {"title_id": title_id, "format": "json"})
        detail = payload.get("success", {}).get("titleDetailView", {})
        groups = detail.get("chapterListGroup", [])

        first_count = 0
        mid_count = 0
        last_count = 0
        for group in groups:
            first_count += len(group.get("firstChapterList", []))
            mid_count += len(group.get("midChapterList", []))
            last_count += len(group.get("lastChapterList", []))

        downloadable = first_count + last_count
        total = downloadable + mid_count
        eligible = last_count > 0 or (downloadable > 0 and total == downloadable)
        self._eligibility_cache[title_id] = eligible
        return eligible

    def search_downloadable_titles(self, query, existing_ids=None, limit=20):
        normalized = query.strip().casefold()
        if not normalized:
            return []

        existing_ids = {str(title_id) for title_id in (existing_ids or [])}
        candidates = [
            title
            for title in self.load_all_titles()
            if normalized in title.name.casefold() and str(title.title_id) not in existing_ids
        ]
        candidates.sort(
            key=lambda title: (
                not title.name.casefold().startswith(normalized),
                len(title.name),
                title.name.casefold(),
            )
        )

        eligible = []
        for title in candidates:
            if self.latest_chapter_downloadable(title.title_id):
                eligible.append(title)
                if len(eligible) >= limit:
                    break

        return eligible
