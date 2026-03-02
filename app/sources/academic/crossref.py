from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import settings
from app.sources.base import BaseSource

logger = logging.getLogger(__name__)


class CrossRefSource(BaseSource):
    """CrossRef API for closed-access journal metadata (Nature, Science, etc.)."""

    name = "crossref_journals"
    country = "intl"
    language = "en"
    category = "science"

    # ISSN codes for major journals (issn, display_name, category)
    journals: list[tuple[str, str, str]] = [
        # Top multidisciplinary journals
        ("0028-0836", "Nature", "science"),
        ("0036-8075", "Science", "science"),
        ("0092-8674", "Cell", "science"),
        ("2041-1723", "Nature Communications", "science"),
        ("2375-2548", "Science Advances", "science"),

        # Nature family - specialized
        ("1476-4687", "Nature Biotechnology", "science"),
        ("1745-2473", "Nature Physics", "science"),
        ("1748-3387", "Nature Nanotechnology", "science"),
        ("1471-0072", "Nature Reviews Molecular Cell Biology", "science"),
        ("1078-8956", "Nature Medicine", "science"),
        ("1546-1726", "Nature Neuroscience", "science"),
        ("1529-2908", "Nature Immunology", "science"),
        ("1061-4036", "Nature Genetics", "science"),
        ("1552-4450", "Nature Chemical Biology", "science"),
        ("1755-4330", "Nature Chemistry", "science"),
        ("1476-4660", "Nature Materials", "science"),

        # Cell family
        ("1097-2765", "Molecular Cell", "science"),
        ("1074-7613", "Immunity", "science"),
        ("0896-6273", "Neuron", "science"),
        ("1934-5909", "Cell Stem Cell", "science"),
        ("2211-1247", "Cell Reports", "science"),

        # Other top journals
        ("0027-8424", "PNAS", "science"),
        ("1091-6490", "PNAS", "science"),
        ("1474-1776", "Nature Reviews Genetics", "science"),
        ("1474-1784", "Nature Reviews Cancer", "science"),

        # Medical journals
        ("0028-4793", "New England Journal of Medicine", "science"),
        ("0140-6736", "The Lancet", "science"),
        ("0098-7484", "JAMA", "science"),
        ("1756-1833", "BMJ", "science"),
    ]

    rows_per_journal = 5  # Reduced to 5 to handle more journals

    def __init__(self) -> None:
        super().__init__()
        self._base_url = "https://api.crossref.org/works"
        # CrossRef requests polite pool access with mailto
        self._mailto = getattr(settings, "crossref_mailto", "")

    async def fetch(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for issn, display_name, cat in self.journals:
                try:
                    journal_items = await self._fetch_journal(client, issn, display_name, cat)
                    items.extend(journal_items)
                except Exception as exc:
                    logger.warning("%s: journal %s (%s) failed: %s", self.name, display_name, issn, exc)
                    continue

        return items

    async def _fetch_journal(
        self,
        client: httpx.AsyncClient,
        issn: str,
        display_name: str,
        category: str,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "filter": f"issn:{issn}",
            "sort": "published",
            "order": "desc",
            "rows": self.rows_per_journal,
        }
        if self._mailto:
            params["mailto"] = self._mailto

        resp = await self._get(client, self._base_url, params=params)
        data = resp.json()

        message = data.get("message", {})
        works = message.get("items", [])

        items: list[dict[str, Any]] = []
        for work in works:
            try:
                item = self._parse_work(work, display_name, category)
                if item:
                    items.append(item)
            except Exception as exc:
                logger.warning("%s: failed to parse work: %s", self.name, exc)
                continue

        return items

    def _parse_work(self, work: dict[str, Any], journal_name: str, category: str) -> dict[str, Any] | None:
        title_list = work.get("title", [])
        title = title_list[0].strip() if title_list else ""
        if not title:
            return None

        doi = work.get("DOI", "")
        url = f"https://doi.org/{doi}" if doi else ""
        if not url:
            return None

        # Abstract
        abstract = (work.get("abstract") or "").strip() or None

        # Authors
        authors = []
        for author in work.get("author", []):
            given = author.get("given", "")
            family = author.get("family", "")
            if family:
                full_name = f"{given} {family}".strip() if given else family
                authors.append(full_name)
        author_str = ", ".join(authors) if authors else None

        # Published date
        published_at = None
        pub_date = work.get("published-print") or work.get("published-online")
        if pub_date and "date-parts" in pub_date:
            parts = pub_date["date-parts"][0]
            if len(parts) >= 3:
                try:
                    published_at = datetime(parts[0], parts[1], parts[2], tzinfo=timezone.utc)
                except Exception:
                    pass

        return {
            "agency": journal_name,
            "category": category,
            "title": title,
            "url": url,
            "summary": abstract,
            "author_name": author_str,
            "published_at": published_at,
            "content_hash": self.content_hash(f"{title}|{doi}"),
        }
