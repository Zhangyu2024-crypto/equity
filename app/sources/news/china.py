from __future__ import annotations

from app.sources.news._rss_base import RssSource


class ChinaDailySource(RssSource):
    name = "china_daily"
    display_name = "China Daily"
    country = "cn"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.chinadaily.com.cn/rss/world_rss.xml", "world"),
        ("https://www.chinadaily.com.cn/rss/business_rss.xml", "business"),
        ("https://www.chinadaily.com.cn/rss/technology_rss.xml", "technology"),
    ]
