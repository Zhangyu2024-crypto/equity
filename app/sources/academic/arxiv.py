from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from xml.etree import ElementTree as ET

import httpx

from app.sources.base import BaseSource

logger = logging.getLogger(__name__)


class ArxivSource(BaseSource):
    """arXiv preprint source via Atom API."""

    name = "arxiv"
    country = "intl"
    language = "en"
    category = "science"

    # arXiv categories to monitor (category_code, display_category)
    categories: list[tuple[str, str]] = [
        # Computer Science
        ("cs.AI", "technology"),
        ("cs.LG", "technology"),
        ("cs.CL", "technology"),
        ("cs.CV", "technology"),
        ("cs.CR", "technology"),  # Cryptography
        ("cs.DC", "technology"),  # Distributed Computing
        ("cs.RO", "technology"),  # Robotics

        # Physics
        ("physics.soc-ph", "science"),
        ("physics.bio-ph", "science"),
        ("astro-ph", "science"),  # Astrophysics
        ("cond-mat", "science"),  # Condensed Matter
        ("quant-ph", "science"),  # Quantum Physics

        # Mathematics
        ("math.ST", "science"),  # Statistics
        ("math.OC", "science"),  # Optimization

        # Quantitative fields
        ("q-bio.GN", "science"),  # Genomics
        ("q-bio.NC", "science"),  # Neurons and Cognition
        ("q-bio.QM", "science"),  # Quantitative Methods
        ("q-fin.GN", "business"),  # General Finance
        ("econ.GN", "business"),  # General Economics

        # Statistics
        ("stat.ML", "science"),
        ("stat.AP", "science"),  # Applications
    ]

    max_results_per_category = 15  # Reduced to handle more categories

    def __init__(self) -> None:
        super().__init__()
        self._base_url = "http://export.arxiv.org/api/query"
        self._ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

    async def fetch(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for cat_code, display_cat in self.categories:
                try:
                    cat_items = await self._fetch_category(client, cat_code, display_cat)
                    items.extend(cat_items)
                except Exception as exc:
                    logger.warning("%s: category %s failed: %s", self.name, cat_code, exc)
                    continue

        return items

    async def _fetch_category(
        self,
        client: httpx.AsyncClient,
        category: str,
        display_category: str,
    ) -> list[dict[str, Any]]:
        params = {
            "search_query": f"cat:{category}",
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": self.max_results_per_category,
        }

        resp = await self._get(client, self._base_url, params=params)
        root = ET.fromstring(resp.content)

        items: list[dict[str, Any]] = []
        for entry in root.findall("atom:entry", self._ns):
            try:
                item = self._parse_entry(entry, display_category)
                if item:
                    items.append(item)
            except Exception as exc:
                logger.warning("%s: failed to parse entry: %s", self.name, exc)
                continue

        return items

    def _parse_entry(self, entry: ET.Element, display_category: str) -> dict[str, Any] | None:
        title_el = entry.find("atom:title", self._ns)
        title = (title_el.text or "").strip() if title_el is not None else ""
        if not title:
            return None

        id_el = entry.find("atom:id", self._ns)
        arxiv_id = (id_el.text or "").strip() if id_el is not None else ""
        url = arxiv_id if arxiv_id.startswith("http") else f"https://arxiv.org/abs/{arxiv_id.split('/')[-1]}"

        summary_el = entry.find("atom:summary", self._ns)
        summary = (summary_el.text or "").strip() if summary_el is not None else None

        # Authors
        authors = []
        for author_el in entry.findall("atom:author", self._ns):
            name_el = author_el.find("atom:name", self._ns)
            if name_el is not None and name_el.text:
                authors.append(name_el.text.strip())
        author_str = ", ".join(authors) if authors else None

        # Published date
        published_el = entry.find("atom:published", self._ns)
        published_at = None
        if published_el is not None and published_el.text:
            try:
                published_at = datetime.fromisoformat(published_el.text.replace("Z", "+00:00"))
            except Exception:
                pass

        # Primary category
        primary_cat_el = entry.find("arxiv:primary_category", self._ns)
        primary_cat = primary_cat_el.get("term") if primary_cat_el is not None else ""

        return {
            "agency": f"arXiv {primary_cat}" if primary_cat else "arXiv",
            "category": display_category,
            "title": title,
            "url": url,
            "summary": summary,
            "author_name": author_str,
            "published_at": published_at,
            "content_hash": self.content_hash(f"{title}|{arxiv_id}"),
        }
