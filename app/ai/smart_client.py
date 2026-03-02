"""SmartAIClient — LLM methods for the smart subscription system.

Composes an ``AIClient`` instance and provides high-level methods for
source planning, semantic matching, topic analysis, digest generation
and strategy adjustment.  Every method includes a heuristic fallback so
that the system degrades gracefully when the OpenAI API is unavailable.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from app.config import settings

from .client import AIClient, _clamp_score, _extract_json_fragment
from .smart_prompts import (
    ANALYSIS_SYSTEM,
    ANALYSIS_USER,
    SMART_DIGEST_SYSTEM,
    SMART_DIGEST_USER,
    SMART_MATCH_SYSTEM,
    SMART_MATCH_USER,
    SOURCE_PLANNER_SYSTEM,
    SOURCE_PLANNER_USER,
    STRATEGY_ADJUST_SYSTEM,
    STRATEGY_ADJUST_USER,
)

logger = logging.getLogger(__name__)


class SmartAIClient:
    """LLM methods dedicated to the smart-subscription pipeline."""

    def __init__(self, ai_client: Optional[AIClient] = None) -> None:
        self.ai = ai_client or AIClient()

    # ------------------------------------------------------------------
    # 1. Source planning
    # ------------------------------------------------------------------

    async def plan_sources(
        self,
        user_query: str,
        user_context: Optional[str],
        source_catalog: str,
    ) -> dict[str, Any]:
        """Call LLM to produce a structured source strategy from the user query.

        Returns a dict with keys: entities, topics, keywords, sources,
        platforms, languages, update_frequency, analysis_depth, reasoning.
        Falls back to a keyword-based default strategy on failure.
        """
        if not self.ai.available:
            return self._default_strategy(user_query)

        user_prompt = SOURCE_PLANNER_USER.format(
            user_query=user_query.strip(),
            user_context=(user_context or "None").strip(),
            source_catalog=source_catalog,
        )
        try:
            raw = await self.ai.chat(
                model=settings.openai_digest_model,
                system=SOURCE_PLANNER_SYSTEM,
                user=user_prompt,
                temperature=0.3,
                max_tokens=2000,
            )
            strategy = json.loads(_extract_json_fragment(raw))
            self._validate_strategy(strategy)
            return strategy
        except Exception:
            logger.exception("Source planning failed — using default strategy")
            return self._default_strategy(user_query)

    # ------------------------------------------------------------------
    # 2. Smart article matching
    # ------------------------------------------------------------------

    async def smart_match_articles(
        self,
        user_query: str,
        strategy: dict[str, Any],
        source_weights: dict[str, float],
        articles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Semantically match articles in batches of 30.

        Returns a list of dicts, each containing: article_id, is_match,
        relevance_score, reason, key_entities, sentiment, ai_summary.
        """
        if not articles:
            return []
        if not self.ai.available:
            return self._heuristic_smart_match(strategy, articles)

        batch_size = 30
        all_results: list[dict[str, Any]] = []
        for start in range(0, len(articles), batch_size):
            chunk = articles[start : start + batch_size]
            payload = [
                {
                    "article_id": int(a["id"]),
                    "title": str(a.get("title") or ""),
                    "summary": str(a.get("summary") or "")[:500],
                    "agency": str(a.get("agency") or ""),
                    "category": str(a.get("category") or ""),
                    "country": str(a.get("country") or ""),
                    "platform": str(a.get("platform") or ""),
                }
                for a in chunk
            ]

            user_prompt = SMART_MATCH_USER.format(
                user_query=user_query.strip(),
                entities=json.dumps(strategy.get("entities", []), ensure_ascii=False),
                topics=json.dumps(strategy.get("topics", []), ensure_ascii=False),
                keywords=json.dumps(strategy.get("keywords", []), ensure_ascii=False),
                source_weights=json.dumps(source_weights, ensure_ascii=False),
                articles_json=json.dumps(payload, ensure_ascii=False),
            )
            try:
                raw = await self.ai.chat(
                    model=settings.openai_match_model,
                    system=SMART_MATCH_SYSTEM,
                    user=user_prompt,
                    temperature=0.0,
                    max_tokens=3000,
                )
                parsed = self._parse_smart_match(raw)
            except Exception:
                logger.exception(
                    "Smart match failed for batch %d — heuristic fallback",
                    start // batch_size,
                )
                parsed = self._heuristic_smart_match(strategy, chunk)

            # Guarantee one result per article in the batch
            parsed_by_id = {int(r["article_id"]): r for r in parsed}
            for a in chunk:
                aid = int(a["id"])
                row = parsed_by_id.get(aid, {
                    "article_id": aid,
                    "is_match": False,
                    "relevance_score": 0.0,
                    "reason": "missing-from-model-output",
                    "key_entities": [],
                    "sentiment": "neutral",
                    "ai_summary": "",
                })
                all_results.append(row)

        return all_results

    # ------------------------------------------------------------------
    # 3. Topic analysis
    # ------------------------------------------------------------------

    async def analyze_topic(
        self,
        user_query: str,
        clusters_json: str,
        period_start: str,
        period_end: str,
        analysis_config: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Produce an adaptive multi-source analysis driven by analysis_config."""
        config = analysis_config or self._default_analysis_config()
        if not self.ai.available:
            return self._default_analysis(config)

        user_prompt = ANALYSIS_USER.format(
            user_query=user_query.strip(),
            period_start=period_start,
            period_end=period_end,
            analysis_config_json=json.dumps(config, ensure_ascii=False, indent=2),
            clusters_json=clusters_json,
        )
        try:
            raw = await self.ai.chat(
                model=settings.openai_digest_model,
                system=ANALYSIS_SYSTEM,
                user=user_prompt,
                temperature=0.3,
                max_tokens=3000,
            )
            return json.loads(_extract_json_fragment(raw))
        except Exception:
            logger.exception("Topic analysis failed — returning empty analysis")
            return self._default_analysis(config)

    # ------------------------------------------------------------------
    # 4. Smart digest generation
    # ------------------------------------------------------------------

    async def generate_smart_digest(
        self,
        user_query: str,
        analysis_json: str,
        articles_json: str,
        language: str,
        analysis_config: Optional[dict[str, Any]] = None,
    ) -> str:
        """Generate a personalised Markdown digest."""
        config = analysis_config or self._default_analysis_config()
        if not self.ai.available:
            return "## Smart Digest (Heuristic)\n\nAI client unavailable."

        user_prompt = SMART_DIGEST_USER.format(
            language=(language or "en").strip() or "en",
            user_query=user_query.strip(),
            analysis_config_json=json.dumps(config, ensure_ascii=False, indent=2),
            analysis_json=analysis_json,
            articles_json=articles_json,
        )
        try:
            return await self.ai.chat(
                model=settings.openai_digest_model,
                system=SMART_DIGEST_SYSTEM,
                user=user_prompt,
                temperature=0.3,
                max_tokens=3000,
            )
        except Exception:
            logger.exception("Smart digest generation failed — bullet fallback")
            return "## Smart Digest (Fallback)\n\nDigest generation encountered an error."

    # ------------------------------------------------------------------
    # 5. Strategy adjustment
    # ------------------------------------------------------------------

    async def adjust_strategy(
        self,
        current_strategy: dict[str, Any],
        performance_data: dict[str, Any],
        feedback: Optional[str],
    ) -> dict[str, Any]:
        """Refine the monitoring strategy based on performance metrics."""
        if not self.ai.available:
            return current_strategy

        user_prompt = STRATEGY_ADJUST_USER.format(
            current_strategy=json.dumps(current_strategy, ensure_ascii=False, indent=2),
            period_days=performance_data.get("period_days", 7),
            total_matched=performance_data.get("total_matched", 0),
            avg_relevance=performance_data.get("avg_relevance", 0.0),
            source_hit_rates=json.dumps(
                performance_data.get("source_hit_rates", {}), ensure_ascii=False,
            ),
            high_relevance_count=performance_data.get("high_relevance_count", 0),
            low_relevance_count=performance_data.get("low_relevance_count", 0),
            feedback=(feedback or "None").strip(),
        )
        try:
            raw = await self.ai.chat(
                model=settings.openai_digest_model,
                system=STRATEGY_ADJUST_SYSTEM,
                user=user_prompt,
                temperature=0.3,
                max_tokens=2000,
            )
            updated = json.loads(_extract_json_fragment(raw))
            self._validate_strategy(updated)
            return updated
        except Exception:
            logger.exception("Strategy adjustment failed — keeping current strategy")
            return current_strategy

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_strategy(strategy: dict[str, Any]) -> None:
        """Minimal validation of strategy structure."""
        if not isinstance(strategy.get("keywords"), list):
            strategy["keywords"] = []
        if not isinstance(strategy.get("sources"), dict):
            strategy["sources"] = {
                "priority_high": [],
                "priority_medium": [],
                "priority_low": [],
            }
        if not isinstance(strategy.get("entities"), list):
            strategy["entities"] = []
        if not isinstance(strategy.get("topics"), list):
            strategy["topics"] = []

        # Validate analysis_config — ensure structural integrity
        ac = strategy.get("analysis_config")
        if isinstance(ac, dict):
            if not isinstance(ac.get("output_sections"), list) or not ac["output_sections"]:
                ac["output_sections"] = SmartAIClient._default_analysis_config()["output_sections"]
            if not isinstance(ac.get("tracking_dimensions"), list):
                ac["tracking_dimensions"] = ["sentiment_trend"]
            if not ac.get("mode"):
                ac["mode"] = "news_monitoring"
            if not ac.get("guiding_question"):
                ac["guiding_question"] = ""

    @staticmethod
    def _default_strategy(user_query: str) -> dict[str, Any]:
        """Keyword-based fallback strategy when LLM is unavailable."""
        words = [w.strip() for w in user_query.split() if len(w.strip()) > 2]
        return {
            "entities": [],
            "topics": [],
            "keywords": words[:15],
            "sources": {
                "priority_high": [],
                "priority_medium": [],
                "priority_low": [],
            },
            "platforms": ["rss"],
            "languages": ["en"],
            "update_frequency": "daily",
            "analysis_depth": "standard",
            "analysis_config": SmartAIClient._default_analysis_config(),
            "reasoning": "Fallback: keywords extracted from user query (LLM unavailable)",
        }

    @staticmethod
    def _default_analysis_config() -> dict[str, Any]:
        """Fallback analysis config (news monitoring mode) for backward compat."""
        return {
            "mode": "news_monitoring",
            "guiding_question": "What are the latest developments?",
            "output_sections": [
                {"key": "timeline", "title": "Timeline", "description": "Chronological event list"},
                {"key": "key_events", "title": "Key Events", "description": "Most important developments"},
                {"key": "trends", "title": "Trends & Outlook", "description": "Emerging patterns"},
                {"key": "stance_analysis", "title": "Source Perspectives", "description": "How different sources report"},
                {"key": "predictions", "title": "Predictions", "description": "What may happen next"},
            ],
            "tracking_dimensions": ["sentiment_trend"],
            "assessment_criteria": "Newsworthiness, source consensus, recency",
        }

    @staticmethod
    def _default_analysis(config: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        """Empty analysis in the adaptive format."""
        sections: dict[str, Any] = {}
        if config:
            for sec in config.get("output_sections", []):
                sections[sec["key"]] = []
        else:
            sections = {
                "timeline": [],
                "key_events": [],
                "trends": {"short_term": "Analysis unavailable", "medium_term": "Analysis unavailable", "signals_to_watch": []},
                "stance_analysis": {},
                "predictions": [],
            }

        tracking: dict[str, Any] = {}
        if config:
            for dim in config.get("tracking_dimensions", []):
                tracking[dim] = None

        return {
            "sections": sections,
            "tracking_snapshot": tracking,
            "confidence": 0.0,
            "meta": {"article_count": 0, "source_count": 0, "period": "N/A"},
        }

    def _parse_smart_match(self, raw: str) -> list[dict[str, Any]]:
        """Parse LLM output into normalised match results."""
        fragment = _extract_json_fragment(raw)
        parsed = json.loads(fragment)

        if isinstance(parsed, dict) and isinstance(parsed.get("matches"), list):
            rows = parsed["matches"]
        elif isinstance(parsed, list):
            rows = parsed
        else:
            raise ValueError("Smart match output is not a JSON array")

        normalised: list[dict[str, Any]] = []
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

            entities = item.get("key_entities", [])
            if not isinstance(entities, list):
                entities = []

            normalised.append({
                "article_id": aid,
                "is_match": is_match,
                "relevance_score": score,
                "reason": str(item.get("reason") or "").strip(),
                "key_entities": entities,
                "sentiment": str(item.get("sentiment") or "neutral").strip(),
                "ai_summary": str(item.get("ai_summary") or "").strip(),
            })
        return normalised

    @staticmethod
    def _heuristic_smart_match(
        strategy: dict[str, Any],
        articles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Simple keyword-based fallback matching."""
        keywords = [kw.lower() for kw in strategy.get("keywords", [])]
        results: list[dict[str, Any]] = []
        for article in articles:
            aid = int(article["id"])
            text = (
                f"{article.get('title', '')}\n{article.get('summary', '')}"
            ).lower()

            if not keywords:
                score, is_match = 0.35, True
            else:
                hits = sum(1 for kw in keywords if kw in text)
                score = round(hits / max(len(keywords), 1), 4)
                is_match = hits > 0

            results.append({
                "article_id": aid,
                "is_match": is_match,
                "relevance_score": score,
                "reason": "heuristic-fallback",
                "key_entities": [],
                "sentiment": "neutral",
                "ai_summary": (
                    article.get("summary") or article.get("title", "")
                )[:300].strip(),
            })
        return results
