from __future__ import annotations

import logging
from typing import Any

from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class TwitterSource(SocialSource):
    """Twitter/X source (Premium - requires paid API access).

    Pricing (as of 2026):
    - Basic: $200/month (10,000 reads/month)
    - Pro: $5,000/month (1,000,000 reads/month)
    - Enterprise: Custom pricing

    This is a placeholder implementation. To enable:
    1. Subscribe to Twitter API at https://developer.x.com/
    2. Set environment variables:
       - TWITTER_API_KEY
       - TWITTER_API_SECRET
       - TWITTER_BEARER_TOKEN
    3. Enable this source in admin panel
    """

    name = "twitter_x"
    platform = "twitter"
    country = "xx"
    language = "en"
    category = "news"

    # Premium source metadata
    IS_PREMIUM = True
    REQUIRES_AUTH = True
    COST_LEVEL = "high"  # $200+/month
    COST_INFO = "Basic: $200/mo (10k reads), Pro: $5k/mo (1M reads)"

    def __init__(self) -> None:
        super().__init__()
        self._api_key = ""  # Load from settings
        self._api_secret = ""
        self._bearer_token = ""
        self._is_configured = False

    async def fetch(self) -> list[dict[str, Any]]:
        """Fetch tweets from Twitter API v2.

        This is a placeholder. Actual implementation requires:
        - tweepy library
        - Valid API credentials
        - Rate limit handling
        """
        if not self._is_configured:
            logger.warning(
                "%s: Not configured. Please set Twitter API credentials in settings.",
                self.name,
            )
            return []

        logger.info("%s: Premium source not yet implemented", self.name)
        return []

    def get_config_template(self) -> dict[str, Any]:
        """Return configuration template for admin UI."""
        return {
            "api_key": {
                "type": "string",
                "label": "API Key",
                "label_zh": "API 密钥",
                "required": True,
                "secret": True,
            },
            "api_secret": {
                "type": "string",
                "label": "API Secret",
                "label_zh": "API 密钥（Secret）",
                "required": True,
                "secret": True,
            },
            "bearer_token": {
                "type": "string",
                "label": "Bearer Token",
                "label_zh": "Bearer Token",
                "required": True,
                "secret": True,
            },
            "search_queries": {
                "type": "array",
                "label": "Search Queries",
                "label_zh": "搜索关键词",
                "default": ["breaking news", "urgent"],
                "description": "Keywords to search for",
                "description_zh": "要搜索的关键词",
            },
            "max_results": {
                "type": "integer",
                "label": "Max Results per Query",
                "label_zh": "每次查询最大结果数",
                "default": 100,
                "min": 10,
                "max": 100,
            },
        }
