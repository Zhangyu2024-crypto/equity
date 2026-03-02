from __future__ import annotations

import logging
from typing import Any

from app.sources.base import BaseSource

logger = logging.getLogger(__name__)


class BloombergSource(BaseSource):
    """Bloomberg Terminal/API source (Premium - requires subscription).

    Pricing:
    - Bloomberg Terminal: ~$24,000/year per user
    - Bloomberg API: Custom pricing (enterprise only)

    This is a placeholder implementation. To enable:
    1. Subscribe to Bloomberg Terminal or API
    2. Set environment variables:
       - BLOOMBERG_API_KEY
       - BLOOMBERG_API_SECRET
    3. Enable this source in admin panel
    """

    name = "bloomberg"
    platform = "bloomberg"
    country = "us"
    language = "en"
    category = "finance"

    # Premium source metadata
    IS_PREMIUM = True
    REQUIRES_AUTH = True
    COST_LEVEL = "high"  # $24k+/year
    COST_INFO = "Terminal: ~$24k/year, API: Custom enterprise pricing"

    def __init__(self) -> None:
        super().__init__()
        self._api_key = ""
        self._api_secret = ""
        self._is_configured = False

    async def fetch(self) -> list[dict[str, Any]]:
        """Fetch news from Bloomberg API.

        This is a placeholder. Actual implementation requires:
        - Bloomberg API access
        - Valid credentials
        - Enterprise agreement
        """
        if not self._is_configured:
            logger.warning(
                "%s: Not configured. Please set Bloomberg API credentials.",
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
            "topics": {
                "type": "array",
                "label": "Topics",
                "label_zh": "主题",
                "default": ["markets", "economy", "politics"],
                "description": "Topics to monitor",
                "description_zh": "要监控的主题",
            },
        }
