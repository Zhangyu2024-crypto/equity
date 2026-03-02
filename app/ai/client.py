from __future__ import annotations

import asyncio
import json
import logging
import random
from typing import Any, Optional

from app.config import settings

from .prompts import (
    DIGEST_SYSTEM,
    DIGEST_USER,
    MATCH_SYSTEM,
    MATCH_USER,
    SUMMARIZE_SYSTEM,
    SUMMARIZE_USER,
)

try:
    from openai import AsyncOpenAI  # type: ignore[import-untyped]
except Exception:  # pragma: no cover – optional dependency
    AsyncOpenAI = None  # type: ignore[assignment,misc]

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    raw = text.strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        if lines:
            lines = lines[1:]
        while lines and lines[-1].strip().startswith("```"):
            lines.pop()
        return "\n".join(lines).strip()
    return raw


def _extract_json_fragment(text: str) -> str:
    raw = _strip_code_fences(text)
    if raw.startswith("{") or raw.startswith("["):
        return raw
    # Try to find a JSON array
    left = raw.find("[")
    right = raw.rfind("]")
    if left != -1 and right != -1 and left < right:
        return raw[left : right + 1]
    # Try to find a JSON object
    left = raw.find("{")
    right = raw.rfind("}")
    if left != -1 and right != -1 and left < right:
        return raw[left : right + 1]
    return raw


def _clamp_score(value: Any) -> float:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return 0.0
    if score > 1.0:
        score = score / 100.0
    return max(0.0, min(1.0, score))


# ---------------------------------------------------------------------------
# AI Client
# ---------------------------------------------------------------------------

class AIClient:
    """Async wrapper around OpenAI with semaphore-based concurrency control."""

    def __init__(self) -> None:
        self._semaphore = asyncio.Semaphore(max(1, settings.ai_max_concurrent))
        self._batch_size = max(1, settings.ai_batch_size)
        self._max_retries = 3

        self._enabled = bool(settings.openai_api_key) and AsyncOpenAI is not None
        self._client: Optional[Any] = None
        if self._enabled:
            kwargs: dict[str, Any] = {"api_key": settings.openai_api_key}
            if settings.openai_base_url:
                kwargs["base_url"] = settings.openai_base_url
            self._client = AsyncOpenAI(**kwargs)
        else:
            logger.warning("OpenAI client disabled — using heuristic fallback")

    @property
    def available(self) -> bool:
        return self._client is not None

    # ── Low-level chat completion with retry ──────────────────────

    async def _chat(
        self,
        *,
        model: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        if not self._client:
            raise RuntimeError("OpenAI client is not available")

        async with self._semaphore:
            for attempt in range(1, self._max_retries + 1):
                try:
                    response = await self._client.chat.completions.create(
                        model=model,
                        messages=[
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    content = ""
                    if response.choices and response.choices[0].message:
                        content = response.choices[0].message.content or ""
                    if not content.strip():
                        raise ValueError("Empty response from OpenAI")
                    return content
                except Exception as exc:
                    if attempt >= self._max_retries:
                        raise
                    wait = min(8.0, (2 ** attempt) + random.random())
                    logger.warning(
                        "OpenAI call failed (attempt %d/%d): %s — retrying in %.1fs",
                        attempt, self._max_retries, exc, wait,
                    )
                    await asyncio.sleep(wait)

        raise RuntimeError("Unexpected retry loop exit")  # pragma: no cover

    # ── Public low-level chat (for external modules) ────────────

    async def chat(
        self,
        *,
        model: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Public delegate to ``_chat`` for use by SmartAIClient and others."""
        return await self._chat(
            model=model,
            system=system,
            user=user,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    # ── Heuristic fallback (no API) ───────────────────────────────

    def _heuristic_match(
        self, query_keywords: Optional[str], articles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        keywords = [
            kw.strip().lower()
            for kw in (query_keywords or "").split(",")
            if kw.strip()
        ]
        results: list[dict[str, Any]] = []
        for article in articles:
            article_id = int(article["id"])
            text = f"{article.get('title', '')}\n{article.get('summary', '')}".lower()

            if not keywords:
                score, is_match = 0.35, True
            else:
                hits = sum(1 for kw in keywords if kw in text)
                score = hits / max(len(keywords), 1)
                is_match = hits > 0

            results.append({
                "article_id": article_id,
                "is_match": is_match,
                "relevance_score": round(score, 4),
                "reason": "heuristic-fallback",
                "ai_summary": (article.get("summary") or article.get("title", ""))[:300].strip(),
            })
        return results

    # ── Parse match output ────────────────────────────────────────

    def _parse_match_output(self, raw: str) -> list[dict[str, Any]]:
        fragment = _extract_json_fragment(raw)
        parsed = json.loads(fragment)

        if isinstance(parsed, dict) and isinstance(parsed.get("matches"), list):
            rows = parsed["matches"]
        elif isinstance(parsed, list):
            rows = parsed
        else:
            raise ValueError("Match output is not a JSON array")

        normalized: list[dict[str, Any]] = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            aid = item.get("article_id", item.get("id"))
            try:
                aid = int(aid)
            except (TypeError, ValueError):
                continue

            score = _clamp_score(item.get("relevance_score"))
            flag = item.get("is_match")
            is_match = bool(flag) if isinstance(flag, bool) else score >= 0.35

            normalized.append({
                "article_id": aid,
                "is_match": is_match,
                "relevance_score": score,
                "reason": str(item.get("reason") or "").strip(),
                "ai_summary": str(item.get("ai_summary") or "").strip(),
            })
        return normalized

    # ── Public methods ────────────────────────────────────────────

    async def match_articles(
        self,
        query_prompt: Optional[str],
        query_keywords: Optional[str],
        articles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not articles:
            return []
        if not self._client:
            return self._heuristic_match(query_keywords, articles)

        all_rows: list[dict[str, Any]] = []
        for start in range(0, len(articles), self._batch_size):
            chunk = articles[start : start + self._batch_size]
            payload = [
                {
                    "article_id": int(a["id"]),
                    "title": str(a.get("title") or ""),
                    "summary": str(a.get("summary") or ""),
                    "agency": str(a.get("agency") or ""),
                    "category": str(a.get("category") or ""),
                    "country": str(a.get("country") or ""),
                }
                for a in chunk
            ]

            user_prompt = MATCH_USER.format(
                query_prompt=(query_prompt or "").strip(),
                query_keywords=(query_keywords or "").strip(),
                articles_json=json.dumps(payload, ensure_ascii=False),
            )

            try:
                raw = await self._chat(
                    model=settings.openai_match_model,
                    system=MATCH_SYSTEM,
                    user=user_prompt,
                    temperature=0.0,
                    max_tokens=1500,
                )
                parsed = self._parse_match_output(raw)
            except Exception:
                logger.exception("Semantic match failed — heuristic fallback for batch")
                parsed = self._heuristic_match(query_keywords, chunk)

            # Ensure one result per article in the batch
            parsed_by_id = {int(r["article_id"]): r for r in parsed}
            for a in chunk:
                aid = int(a["id"])
                row = parsed_by_id.get(aid, {
                    "article_id": aid,
                    "is_match": False,
                    "relevance_score": 0.0,
                    "reason": "missing-from-model-output",
                    "ai_summary": "",
                })
                all_rows.append(row)

        return all_rows

    async def generate_digest(
        self, articles: list[dict[str, Any]], language: str,
    ) -> str:
        if not articles:
            return "No relevant updates in this digest window."

        if not self._client:
            lines = ["## Briefing (Heuristic)", ""]
            for a in articles[:12]:
                lines.append(f"- [{a.get('title', 'Untitled')}]({a.get('url', '#')})")
            return "\n".join(lines)

        user_prompt = DIGEST_USER.format(
            language=(language or "en").strip() or "en",
            articles_json=json.dumps(articles, ensure_ascii=False),
        )
        try:
            return await self._chat(
                model=settings.openai_digest_model,
                system=DIGEST_SYSTEM,
                user=user_prompt,
                temperature=0.3,
                max_tokens=2200,
            )
        except Exception:
            logger.exception("Digest generation failed — bullet fallback")
            lines = ["## Briefing (Fallback)", ""]
            for a in articles[:12]:
                lines.append(f"- [{a.get('title', 'Untitled')}]({a.get('url', '#')})")
            return "\n".join(lines)

    async def summarize_article(self, title: str, summary: Optional[str]) -> str:
        text = (summary or "").strip()
        if not self._client:
            return (text or title).strip()[:320]

        user_prompt = SUMMARIZE_USER.format(title=title.strip(), summary=text)
        try:
            output = await self._chat(
                model=settings.openai_match_model,
                system=SUMMARIZE_SYSTEM,
                user=user_prompt,
                temperature=0.2,
                max_tokens=240,
            )
            return output.strip()
        except Exception:
            logger.exception("Article summarization failed — local fallback")
            return (text or title).strip()[:320]
