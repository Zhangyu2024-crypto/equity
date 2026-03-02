# 社交媒体平台信息获取调研报告

> 调研日期：2026-03-02
> 项目背景：AI 驱动新闻监控与推送平台，已有 60+ 新闻 RSS 源，技术栈 FastAPI + SQLite + SQLAlchemy + httpx

---

## 一、平台接入优先级矩阵

| 优先级 | 平台 | 成本 | 开放度 | 新闻价值 | 推荐 Python 库 | 备注 |
|:------:|------|:----:|:------:|:--------:|---------------|------|
| P0 | Telegram | 免费 | ★★★★★ | ★★★★ | telethon / pyrogram / httpx | 公开频道直读，零成本 |
| P0 | Reddit | 免费 | ★★★★ | ★★★★ | asyncpraw / httpx | OAuth 100 QPM |
| P0 | YouTube | 免费(配额制) | ★★★★ | ★★★★ | httpx + RSS | 频道 RSS 无限制 |
| P1 | Bluesky | 免费 | ★★★★★ | ★★★ | atproto / httpx | Firehose 全网流，增长快 |
| P1 | Mastodon | 免费 | ★★★★★ | ★★★ | mastodon.py / httpx | 去中心化，多实例碎片化 |
| P1.5 | Twitter/X | $200/月起 | ★★ | ★★★★★ | tweepy / httpx | 新闻价值极高但成本高 |
| P2 | Discord | 免费(需邀请) | ★★★ | ★★★ | discord.py | 特定社区有价值 |
| P3 | Facebook | 审批制 | ★ | ★★★ | — | Graph API 权限严格 |
| P3 | Instagram | 授权账号 | ★ | ★★ | instaloader | 仅 Business/Creator |
| P3 | TikTok | 审批制 | ★★ | ★★★ | — | Research API 需审批 |
| P3 | LinkedIn | 封闭 | ★ | ★★★(B2B) | — | 几乎完全封闭 |
| P3 | Threads | 审批制 | ★ | ★★ | — | Meta 生态，权限封闭 |
| P4 | 微博 | 权限有限 | ★★ | ★★★(中文圈) | — | 个人开发者权限极低 |
| P4 | 微信公众号 | 认证服务号 | ★ | ★★★★(中文圈) | — | 门槛高 |
| P4 | 抖音 | 审批制 | ★ | ★★★(中文圈) | — | 开放平台审批制 |

---

## 二、P0 平台详细分析

### 2.1 Telegram

#### API 概述

| 项目 | 说明 |
|------|------|
| 官方 API | Bot API（免费、稳定） + MTProto（更底层） |
| 费用 | 完全免费 |
| 认证要求 | 创建 Bot（@BotFather），获取 Token |
| Rate Limit | 群发约 30 msg/s，轮询无硬性限制但有 FloodWait 机制 |

#### 获取方式

1. **Bot API（推荐）**
   - 公开频道：bot 加入频道后可读取全部消息
   - 支持 Webhook / Long Polling 两种模式
   - 直接用 `httpx` 调用 REST 接口即可，无需额外依赖

2. **MTProto（Telethon / Pyrogram）**
   - 无需 bot 在频道内，可直接读取公开频道历史
   - 支持搜索、按日期范围拉取
   - 需要 `api_id` + `api_hash`（在 my.telegram.org 申请）

3. **第三方工具**
   - [pytopicgram](https://www.sciencedirect.com/science/article/pii/S2352711025001086)：专门做频道数据提取 + 话题建模

#### 技术方案

```
方案 A（轻量，推荐起步）：
  httpx → Bot API → Webhook/Long Polling → 增量拉取新消息

方案 B（全量历史）：
  Telethon → MTProto → 读取公开频道完整历史 + 增量监听
```

#### Adapter 设计

```python
# source_config 示例
{
    "chat_id": "@channel_username",      # 或数字 ID
    "mode": "polling",                    # polling | webhook
    "bot_token": "xxx:yyy",
    "allowed_types": ["text", "photo", "video", "document"]
}

# 游标：update_id（Bot API）或 message_id（按频道）
# 去重键：telegram:{chat_id}:{message_id}
```

#### 合规要点

- 公开频道数据获取合法
- 禁止读取私聊 / 私群
- 遵守平台机器人使用政策

#### 参考链接

- [Telegram Bot API 文档](https://core.telegram.org/bots/api)
- [Telegram Bots FAQ](https://core.telegram.org/bots/faq)
- [Telethon GitHub](https://github.com/LonamiWebs/Telethon)
- [Pyrogram GitHub](https://github.com/pyrogram/pyrogram)

---

### 2.2 Reddit

#### API 概述

| 项目 | 说明 |
|------|------|
| 官方 API | OAuth2 REST API |
| 费用 | 非商业免费；商业用途需单独协议 |
| 认证要求 | 创建 App → 获取 client_id + client_secret |
| Rate Limit | OAuth: 100 QPM / 非 OAuth: 10 QPM |

#### 获取方式

1. **OAuth API（推荐）**
   - 完整功能：subreddit 帖子、评论、搜索、用户信息
   - 异步库 `asyncpraw` 适配现有 async 架构
   - 也可用 `httpx` 直接调 REST 接口

2. **RSS / JSON（兜底）**
   - 每个 subreddit 有 `.rss` 和 `.json` 端点
   - 示例：`https://www.reddit.com/r/worldnews/.rss`
   - 无需认证，但限制更多（10 QPM）

#### 技术方案

```
主链路：OAuth + httpx/asyncpraw → /r/{subreddit}/new.json → 增量拉取
兜底链路：https://www.reddit.com/r/{sub}/.rss（无认证，低频）
```

#### Adapter 设计

```python
# source_config 示例
{
    "subreddit": "worldnews",
    "sort": "new",                        # new | hot | top | rising
    "keyword": null,                       # 可选关键词过滤
    "client_id": "xxx",
    "client_secret": "yyy",
    "limit": 100                           # 每次拉取数量
}

# 游标：fullname (t3_xxx) 或 created_utc + id
# 去重键：reddit:{thing_fullname}
```

#### 合规要点

- **删除同步（强制）**：Reddit 明确要求引用内容被删时必须同步删除
- AI 训练用途限制严格
- 非商业 / 开源 / 学术可免费使用

#### 参考链接

- [Reddit Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)
- [Reddit Data API Terms](https://redditinc.com/policies/data-api-terms)
- [asyncpraw GitHub](https://github.com/praw-dev/asyncpraw)
- [Reddit API Rate Limits 指南](https://painonsocial.com/blog/reddit-api-rate-limits-guide)

---

### 2.3 YouTube

#### API 概述

| 项目 | 说明 |
|------|------|
| 官方 API | Data API v3 |
| 费用 | 免费，默认 10,000 units/day |
| 认证要求 | Google Cloud Console 创建项目 → 启用 API → 获取 API Key |
| Rate Limit | 按 quota 计费，每日午夜 PT 重置 |

#### Quota 成本表

| 操作 | 成本 (units) | 说明 |
|------|:-----------:|------|
| `search.list` | 100 | **极耗配额，尽量避免** |
| `videos.list` | 1 | 获取视频详情 |
| `channels.list` | 1 | 获取频道信息 |
| `commentThreads.list` | 1 | 获取评论 |
| `playlistItems.list` | 1 | 获取播放列表 |

#### 获取方式

1. **频道 RSS（首选，零成本）**
   - URL 格式：`https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}`
   - 完全免费、无限制
   - 返回最新 15 条视频的基本信息
   - 可复用现有 `RssSource` 架构

2. **Data API v3（补充详情）**
   - `videos.list`：补全视频元数据（观看数、点赞等）
   - `commentThreads.list`：获取评论
   - `channels.list`：获取频道信息

3. **第三方 RSS 服务**
   - [RSS.app](https://rss.app/en/rss-feed/create-youtube-rss-feed)
   - [FetchRSS](https://fetchrss.com/source/youtube)

#### 技术方案

```
发现层：频道 RSS（零成本，无限制，复用 RssSource）
详情层：Data API videos.list 补全元数据（1 unit/次）
评论层：Data API commentThreads.list（1 unit/次，按需）
⚠️ 严禁大量调用 search.list（100 units/次）
```

#### Adapter 设计

```python
# source_config 示例
{
    "channel_id": "UCxxxxxx",
    "enable_api_enrichment": true,        # 是否用 API 补全详情
    "enable_comments": false,              # 是否拉取评论
    "quota_budget_per_day": 2000,          # 每日配额预算上限
    "api_key": "AIzaSyXXX"
}

# 游标：publishedAt + videoId
# 去重键：youtube:video:{videoId}
```

#### 合规要点

- 数据存储需遵守 30 天刷新政策
- 不得离线缓存用于替代 API 调用
- 需在界面展示 YouTube 品牌标识

#### 参考链接

- [YouTube Data API v3 入门](https://developers.google.com/youtube/v3/getting-started)
- [Quota 成本计算器](https://developers.google.com/youtube/v3/determine_quota_cost)
- [YouTube 开发者政策](https://developers.google.com/youtube/terms/developer-policies)

---

## 三、P1 平台详细分析

### 3.1 Bluesky (AT Protocol)

#### API 概述

| 项目 | 说明 |
|------|------|
| 协议 | AT Protocol（开放协议，IETF 标准化中） |
| 费用 | 完全免费 |
| 认证要求 | Firehose/Jetstream 无需认证；REST API 部分端点需登录 |
| Rate Limit | PDS/IP 级别限额，参见官方文档 |

#### 获取方式

1. **Jetstream（推荐入门）**
   - JSON 格式 WebSocket 流
   - 4 个公共实例可直接连接
   - 支持按 collection / DID 过滤
   - 比 Firehose 简单很多

2. **Firehose（全量）**
   - `com.atproto.sync.subscribeRepos`
   - 无需认证，全网实时数据流
   - 需处理 CBOR/CAR 格式、断连重连、cursor 跳变

3. **REST API**
   - 搜索帖子、用户资料、话题
   - `app.bsky.feed.searchPosts` 等端点

#### 技术方案

```
阶段 1：Jetstream WebSocket → 按关键词/DID 过滤 → 增量消费
阶段 2：Firehose subscribeRepos（全量数据流，处理 CBOR 解码）
```

#### Adapter 设计

```python
# source_config 示例
{
    "mode": "jetstream",                   # jetstream | firehose | rest
    "jetstream_endpoint": "wss://jetstream1.us-east.bsky.network/subscribe",
    "collections": ["app.bsky.feed.post"],
    "dids": [],                            # 空 = 全网
    "keywords": ["breaking", "news"]       # 应用层过滤
}

# 游标：Jetstream 时间戳 / Firehose seq
# 去重键：bluesky:{repo_did}:{rkey}
```

#### 合规要点

- 数据公开，但仍需遵守实例规则和社区规范
- 2026-01 Relay 迁移，需关注断连和 cursor 跳变

#### 参考链接

- [Bluesky Firehose 文档](https://docs.bsky.app/docs/advanced-guides/firehose)
- [Jetstream 介绍](https://docs.bsky.app/blog/jetstream)
- [Bluesky Rate Limits](https://docs.bsky.app/docs/advanced-guides/rate-limits)
- [Bluesky API 目录](https://docs.bsky.app/docs/advanced-guides/api-directory)
- [2026-01 Relay 迁移公告](https://docs.bsky.app/blog/relay-rollout)

---

### 3.2 Mastodon

#### API 概述

| 项目 | 说明 |
|------|------|
| 协议 | ActivityPub（W3C 标准） |
| 费用 | 完全免费 |
| 认证要求 | 公开时间线无需认证 |
| Rate Limit | 300 req/5min（per token） + 7500 req/5min（per IP） |

#### 获取方式

1. **Streaming API（推荐）**
   - SSE / WebSocket 实时流
   - 公共时间线 / 标签时间线 / 本地时间线
   - 类似联邦时间线，可获取该实例已知的所有公开帖子

2. **REST API**
   - `/api/v1/timelines/public`：公共时间线
   - `/api/v1/timelines/tag/{tag}`：标签时间线
   - 支持 `since_id` / `max_id` 分页

3. **RSS**
   - 每个用户有 RSS 端点：`https://{instance}/@{user}.rss`

#### 技术方案

```
主链路：Streaming API → 订阅多实例公共/标签时间线
补充链路：REST API → 按实例增量拉取
⚠️ 多实例碎片化，需按实例分别维护游标和限流状态
```

#### Adapter 设计

```python
# source_config 示例
{
    "instance_base_url": "https://mastodon.social",
    "timeline": "public",                 # public | tag | user
    "tag": null,                           # timeline=tag 时指定
    "mode": "streaming",                   # streaming | polling
    "access_token": null                   # 可选，部分实例需要
}

# 游标：since_id / max_id（按实例分开维护）
# 去重键：mastodon:{instance}:{status_id}
```

#### 推荐实例列表（新闻相关）

| 实例 | 特点 |
|------|------|
| mastodon.social | 最大通用实例 |
| journa.host | 新闻记者社区 |
| newsie.social | 新闻行业 |
| infosec.exchange | 安全资讯 |

#### 合规要点

- 遵守各实例的社区规范和服务条款
- 部分实例可能限制自动化访问

#### 参考链接

- [Mastodon API 文档](https://docs.joinmastodon.org/api/)
- [Mastodon Streaming 方法](https://docs.joinmastodon.org/methods/streaming/)
- [Mastodon Rate Limits](https://docs.joinmastodon.org/api/rate-limits/)
- [Mastodon.py 库文档](https://mastodonpy.readthedocs.io/)

---

## 四、P1.5 Twitter/X

#### API 现状（2026 年 3 月）

| 方案 | 费用 | 读取能力 | 说明 |
|------|------|---------|------|
| Free Tier | 免费 | **不能读取** | 仅写入 1500 推/月 |
| Basic | $200/月 | 有限读取 | 10,000 读/月 |
| Pro | $5,000/月 | 较多读取 | 1,000,000 读/月 |
| Enterprise | 数万$/月 | 全量 | 需联系销售 |
| Pay-per-use | 按量计费 | 灵活 | 2025.12 闭测中，$500 体验券 |

#### 免费替代方案（均有不稳定风险）

| 方案 | 可用性 | 风险 |
|------|--------|------|
| RSS Bridge | 可生成 RSS | 依赖第三方实例 |
| Nitter 实例 | 少量存活 | X 已关闭底层 API（2024.1），需 session token |
| snscrape | 可抓取 | 无 API 依赖但稳定性差 |

#### 建议

- 新闻价值极高，但成本门槛最高
- 先预留架构（实现 Adapter 接口），待预算允许时接入
- 优先考虑 Pay-per-use 模式（更灵活）
- 使用 [X API 成本计算器](https://docs.x.com/x-api/getting-started/pricing) 估算预算

#### 参考链接

- [X API 定价](https://docs.x.com/x-api/getting-started/pricing)
- [X API Rate Limits](https://docs.x.com/x-api/fundamentals/rate-limits)
- [X API 用量/计费](https://docs.x.com/x-api/fundamentals/post-cap)
- [Tweepy 文档](https://docs.tweepy.org/)

---

## 五、P2 Discord

#### API 概述

| 项目 | 说明 |
|------|------|
| 官方 API | Bot API（免费） |
| 费用 | 免费 |
| 认证要求 | 创建 Bot → 获取 Token → 邀请到目标服务器 |
| Rate Limit | 全局 50 req/s，Gateway 120 events/60s/connection |

#### 限制

- Bot 只能访问被邀请到的服务器
- 需要 `MESSAGE_CONTENT` Privileged Intent 才能读取消息内容
- **Self-bot 严格禁止**
- 无法做「全网公开抓取」

#### 适用场景

- 接入特定新闻 / crypto / 技术社区的 Discord 服务器
- 以「合作接入」模式采集，事件驱动优于轮询

#### 参考链接

- [Discord Gateway/Intents](https://docs.discord.com/developers/docs/topics/gateway)
- [Discord Rate Limits](https://discord.com/developers/docs/topics/rate-limits)
- [discord.py 文档](https://discordpy.readthedocs.io/)

---

## 六、P3 平台简要分析

### 6.1 Facebook / Meta

- Graph API 可用但权限审核极严格
- 公开页面访问受限，无法大规模无授权采集
- 建议仅做已授权的品牌页面监控
- 参考：[Meta Graph API](https://developers.facebook.com/docs/graph-api/)

### 6.2 Instagram

- Graph API 仅面向 Business / Creator 账号
- 无稳定的公开数据获取方式
- 建议暂不接入
- 参考：[Instagram Graph API](https://developers.facebook.com/docs/instagram-api/)

### 6.3 TikTok

- Display API + Content Posting API 已开放
- Research API 需审批（地域 + 资质门槛）
- 部分接口默认 600/min 滑窗
- 建议按需申请 Research API
- 参考：[TikTok Display API](https://developers.tiktok.com/doc/display-api-overview)、[TikTok Rate Limits](https://developers.tiktok.com/doc/tiktok-api-v2-rate-limit/)

### 6.4 LinkedIn

- API 总体封闭，Marketing / Community 多为审批制
- 禁止抓取，用途受限
- 建议通过官方合作申请或第三方合规数据供应商
- 参考：[LinkedIn API Access](https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access)、[LinkedIn Rate Limits](https://learn.microsoft.com/en-us/linkedin/shared/api-guide/concepts/rate-limits)

### 6.5 Threads

- Meta 生态，Threads API 已可用但权限偏封闭
- 与 Instagram / Meta 权限体系强绑定
- 适合品牌自有账号运营监控，不适合无授权全网抓取

---

## 七、P4 中国平台

### 7.1 微博

| 项目 | 说明 |
|------|------|
| 开放平台 | [open.weibo.com](https://open.weibo.com/) |
| 个人开发者 | 只能获取自己的微博数据 |
| 商业 API | [openapi.sc.weibo.com](https://openapi.sc.weibo.com/) 另行收费 |
| 替代方案 | 部分账号有 RSS（不稳定） |

### 7.2 微信公众号

| 项目 | 说明 |
|------|------|
| 开放平台 | 需认证服务号 + 开发者资质 |
| 数据范围 | 仅限自有公众号的粉丝/消息数据 |
| 第三方采集 | 法律风险高，不推荐 |
| 替代方案 | 搜狗微信搜索（有限）、商业数据服务 |

### 7.3 抖音

| 项目 | 说明 |
|------|------|
| 开放平台 | [open.douyin.com](https://open.douyin.com/) |
| 权限 | 审批制，应用需审核 |
| Rate Limit | 接口常标注并发/频次控制 |
| 替代方案 | 基本无合法替代 |

### 中国平台通用合规提醒

- 需关注 PIPL（个人信息保护法）
- 数据跨境传输有额外法律要求
- 建议采用「授权账号 + 商业数据服务商」模式

---

## 八、统一数据模型设计

### 8.1 Article 表扩展字段

在现有 `Article` 模型基础上新增：

```python
# 新增字段
platform           = Column(String(20), index=True, default="rss")
    # 可选值: rss | telegram | youtube | reddit | mastodon | bluesky | discord | twitter
platform_item_id   = Column(String(256))
    # 平台原生 ID，与 platform 组合唯一
author_id          = Column(String(128))
    # 作者在平台上的 ID
author_name        = Column(String(128))
    # 作者显示名
author_handle      = Column(String(128))
    # @handle
content_text       = Column(Text)
    # 纯文本内容（社交媒体帖子正文）
canonical_url      = Column(String(1024))
    # 规范化链接
engagement_json    = Column(Text)
    # JSON: {"likes": 0, "comments": 0, "shares": 0, "views": 0}
media_json         = Column(Text)
    # JSON: [{"type": "image", "url": "...", "thumbnail": "..."}]
raw_json           = Column(Text)
    # 原始 API 响应 payload
is_deleted         = Column(Boolean, default=False)
    # 删除同步标记（Reddit 等平台要求）
is_edited          = Column(Boolean, default=False)
    # 编辑标记
parent_item_id     = Column(String(256))
    # 回复/引用的父级 platform_item_id
```

### 8.2 唯一约束与索引

```python
# 唯一约束（与现有 url 唯一约束并存）
__table_args__ = (
    UniqueConstraint('platform', 'platform_item_id', name='uq_platform_item'),
    Index('ix_article_platform', 'platform'),
    Index('ix_article_platform_published', 'platform', 'published_at'),
    Index('ix_article_author', 'author_id'),
)
```

### 8.3 新增 source_state 表

用于管理各数据源的拉取游标和状态：

```python
class SourceState(Base):
    __tablename__ = "source_state"

    source_id       = Column(String(128), primary_key=True)
        # 格式: {platform}:{source_name}，如 telegram:@bbc_news
    cursor_data     = Column(Text)
        # JSON，各平台游标不同：
        # Telegram: {"update_id": 123456}
        # Reddit:   {"after": "t3_xxx", "created_utc": 1709337600}
        # YouTube:  {"last_video_id": "dQw4w9WgXcQ", "published_after": "..."}
        # Bluesky:  {"cursor": 1709337600000, "seq": 12345}
        # Mastodon: {"since_id": "109876543210"}
    last_success_at = Column(DateTime)
    last_error      = Column(Text)
    retry_after     = Column(DateTime)
    error_count     = Column(Integer, default=0)
    created_at      = Column(DateTime, default=func.now())
    updated_at      = Column(DateTime, default=func.now(), onupdate=func.now())
```

### 8.4 各平台字段映射

| Article 字段 | Telegram | Reddit | YouTube | Bluesky | Mastodon |
|-------------|----------|--------|---------|---------|----------|
| platform | "telegram" | "reddit" | "youtube" | "bluesky" | "mastodon" |
| platform_item_id | `{chat_id}:{msg_id}` | `t3_xxx` | `videoId` | `at://did/rkey` | `status_id` |
| title | 消息前 50 字 | post.title | video.title | 帖子前 50 字 | 内容前 50 字 |
| url | `t.me/channel/id` | post.url | `youtu.be/id` | bsky.app 链接 | status URL |
| summary | 消息全文 | post.selftext | description | 帖子全文 | content |
| author_handle | @username | u/username | @channel | @handle.bsky | @user@instance |
| engagement_json | views/forwards | score/comments | views/likes | likes/reposts | favourites/boosts |

---

## 九、架构设计建议

### 9.1 Source 基类泛化

```
BaseSource (抽象基类)
├── RssSource (现有 RSS 新闻源)
├── TelegramSource
├── RedditSource
├── YouTubeSource (RSS 模式复用 RssSource)
├── BlueskySource
├── MastodonSource
├── DiscordSource
└── TwitterSource
```

### 9.2 统一采集调度

```
Scheduler
├── RSS 轮询 (每 10 分钟) ← 现有
├── Telegram 轮询 (每 30 秒) 或 Webhook
├── Reddit 轮询 (每 5 分钟)
├── YouTube RSS 轮询 (每 15 分钟)
├── Bluesky Jetstream (常驻 WebSocket)
├── Mastodon Streaming (常驻 SSE)
└── Discord Gateway (常驻 WebSocket)
```

### 9.3 限流调度器

```
RateLimitScheduler
├── per-platform token bucket
├── 动态读取响应头 (X-RateLimit-Remaining / Retry-After)
├── 全局 jitter + 退避
└── 配额预算管理 (YouTube daily quota)
```

---

## 十、风险清单

| 风险类型 | 描述 | 缓解措施 |
|---------|------|---------|
| SQLite 写锁 | 多平台流式写入导致并发瓶颈 | 短期: WAL + 单写队列；长期: 迁移 PostgreSQL |
| Reddit 删除同步 | 引用内容被删需同步删除 | 定期轮询检查 + is_deleted 标记 |
| X 成本失控 | 关键词扩张导致按量费用突增 | 设定日/月预算上限 + 告警 |
| YouTube 配额耗尽 | search.list 100 units/次极耗配额 | 优先用 RSS 发现，API 仅做补全 |
| Streaming 断线 | Bluesky/Mastodon WebSocket 断连 | 断点续传 + cursor 持久化 + 幂等去重 |
| 平台政策变更 | API 条款/限流随时可能变化 | 抽象 Adapter 层，动态读取限流头 |
| 合规风险 | 无授权采集可能违反平台条款 | 仅采集公开/授权数据 + 审计日志 |
| 中国平台合规 | PIPL + 数据跨境限制 | 使用授权账号 + 合规数据服务商 |

---

## 十一、推荐实施路线

```
Phase 1（立即，1-2 周）
  ├── Telegram Bot API Adapter（与现有通知 Telegram 模块互补）
  ├── YouTube RSS Adapter（几乎可直接复用 RssSource）
  └── Reddit OAuth Adapter

Phase 2（第 3-4 周）
  ├── Bluesky Jetstream Adapter
  ├── Mastodon Streaming Adapter
  └── Article 模型扩展 + source_state 表

Phase 3（第 5-8 周，评估预算）
  ├── Twitter/X Basic 或 Pay-per-use 接入
  ├── Discord Bot 接入（特定服务器）
  └── 统一限流调度器

Phase 4（按需）
  ├── 中国平台（微博商业 API / 微信认证）
  ├── TikTok Research API 申请
  └── PostgreSQL 迁移
```

---

## 十二、核心参考链接汇总

| 平台 | 链接 |
|------|------|
| Telegram Bot API | https://core.telegram.org/bots/api |
| Reddit Data API | https://support.reddithelp.com/hc/en-us/articles/16160319875092 |
| YouTube Data API v3 | https://developers.google.com/youtube/v3/getting-started |
| Bluesky 文档 | https://docs.bsky.app/ |
| Mastodon API | https://docs.joinmastodon.org/api/ |
| X API 定价 | https://docs.x.com/x-api/getting-started/pricing |
| Discord API | https://discord.com/developers/docs |
| TikTok 开发者 | https://developers.tiktok.com/ |
| 微博开放平台 | https://open.weibo.com/ |
| 抖音开放平台 | https://open.douyin.com/ |
