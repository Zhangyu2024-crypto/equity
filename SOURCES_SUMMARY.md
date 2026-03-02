# News Aggregator - Source Summary

## Overview
- **Total Sources**: 114
- **Free Sources**: 112
- **Premium Placeholders**: 2 (Twitter/X, Bloomberg)

## Source Distribution

### By Platform
- RSS/Atom feeds: 102
- Reddit: 4 (worldnews, technology, finance, science)
- Social platforms: 6 (Bluesky, HackerNews, Lobsters, Mastodon, Telegram, YouTube)
- Premium: 2 (Twitter/X, Bloomberg)

### By Tier (Polling Frequency)
- **Tier 1** (5 min): 10 sources - Major global wires, high-traffic social
- **Tier 2** (25 min): 33 sources - Regional majors, specialist outlets
- **Tier 3** (60 min): 71 sources - Niche sources, aggregators

### By Category
- News: 87
- Science: 10 (academic journals, arXiv, preprints)
- World: 6 (think tanks, international affairs)
- Politics: 4 (think tanks)
- Technology: 3 (HackerNews, Lobsters, tech news)
- Finance: 2
- Business: 2

## Source Types

### News Sources (87)
- Global wires: Al Jazeera, BBC, Guardian, TASS
- Regional: 30+ countries covered
- Specialized: Google News by region/topic

### Social Media (10)
- Reddit: 4 specialized feeds (worldnews, technology, finance, science)
- HackerNews: Tech news aggregator
- Lobsters: High-quality tech community
- Mastodon: 6 news-focused instances
- Bluesky: Breaking news keywords
- Telegram: News channels
- YouTube: News channels

### Academic (9)
- arXiv: 23 categories (CS, Physics, Math, Bio, Econ, Stats)
- CrossRef: 15 major journals (Nature, Science, Cell families)
- Open journals: PLOS, bioRxiv, medRxiv, eLife, PeerJ, BMC, Springer Nature OA

### Think Tanks (12)
- US: Brookings, CFR, Carnegie, CSIS, RAND, Atlantic Council, Heritage, Cato, Peterson Institute
- UK: Chatham House
- EU: Bruegel
- Specialized: China Power

### Premium (2 placeholders)
- Twitter/X: $200-5000/month
- Bloomberg: $24k+/year

## Admin Features
- Source registry management UI
- Enable/disable sources
- Filter by platform/tier/premium status
- Bilingual support (EN/ZH)
- Cost level indicators
- Sync sources from code to database

## API Endpoints
- `GET /api/admin/sources/list` - List sources with filtering
- `GET /api/admin/sources/stats` - Source statistics
- `POST /api/admin/sources/sync` - Sync discovered sources
- `POST /api/admin/sources/{id}/enable` - Enable source
- `POST /api/admin/sources/{id}/disable` - Disable source
- `PATCH /api/admin/sources/{id}` - Update source metadata

## Recent Fixes
- Fixed CFR RSS feed URL (404 → working)
- Fixed Chatham House RSS feed URL (403 → working)
- Removed problematic sources (Arab News, old Bluesky)
- Fixed PeerJ RSS URL
- Optimized CrossRef journal count (30 → 15 to avoid timeout)

## Testing Results
- Reddit sources: 100% working (450 items fetched)
- Academic sources: Verified working
- Think tanks: RSS feeds validated
- Social sources: APIs tested and functional
