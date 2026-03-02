# 智能信息分析与推送系统设计方案

> 设计日期：2026-03-02
> 目标：基于 LLM 的自主信息源选择与综合分析系统

---

## 一、系统架构概览

```
用户输入
  ↓
智能订阅管理器 (LLM Agent)
  ├─→ 信息源规划器 (Source Planner)
  │    ├─ 分析用户意图
  │    ├─ 生成信息源策略
  │    └─ 动态调整源权重
  ↓
多源信息采集层 (现有 87 个源)
  ├─ RSS 新闻源 (60+)
  ├─ 社交媒体 (5: Telegram/Reddit/YouTube/Bluesky/Mastodon)
  └─ 未来扩展 (学术/金融/政府)
  ↓
智能过滤与匹配层 (LLM Matcher)
  ├─ 相关性评分
  ├─ 去重与聚类
  └─ 时间线构建
  ↓
综合分析引擎 (LLM Analyzer)
  ├─ 多源交叉验证
  ├─ 事件演化追踪
  ├─ 趋势预测
  └─ 立场分析
  ↓
智能摘要生成器 (LLM Summarizer)
  ├─ 个性化摘要
  ├─ 关键信息提取
  └─ 行动建议
  ↓
定时推送调度器
  └─→ 用户通知 (Email/Telegram/Web)
```

---

## 二、核心模块设计

### 2.1 智能订阅 (SmartSubscription)

扩展现有 `Subscription` 模型，新增 LLM 驱动字段：

```python
class SmartSubscription(Base):
    __tablename__ = "smart_subscriptions"

    id: int
    user_id: int
    name: str  # "美伊关系监控"

    # ── 用户输入（自然语言） ──────────────────────────
    user_query: str  # "我想关注美国和伊朗的关系"
    user_context: str | None  # 可选背景说明

    # ── LLM 生成的结构化策略 ──────────────────────────
    analysis_strategy: str  # JSON: LLM 生成的分析策略
    # {
    #   "entities": ["美国", "伊朗", "拜登", "哈梅内伊"],
    #   "topics": ["外交", "制裁", "核协议", "中东局势"],
    #   "keywords": ["Iran", "US", "sanctions", "nuclear deal"],
    #   "sources": {
    #     "priority_high": ["al_jazeera", "bbc_news", "guardian"],
    #     "priority_medium": ["reddit_worldnews", "telegram_channels"],
    #     "priority_low": ["youtube_channels"]
    #   },
    #   "platforms": ["rss", "reddit", "telegram"],
    #   "languages": ["en", "ar", "fa"],
    #   "update_frequency": "hourly",
    #   "analysis_depth": "comprehensive"
    # }

    source_weights: str  # JSON: 动态源权重
    # {
    #   "al_jazeera": 1.0,
    #   "bbc_news": 0.9,
    #   "reddit_worldnews": 0.7,
    #   ...
    # }

    # ── 运行状态 ──────────────────────────────────────
    is_active: bool = True
    auto_adjust: bool = True  # 是否允许 LLM 自动调整策略
    last_strategy_update: datetime | None
    last_analysis_at: datetime | None

    # ── 推送配置 ──────────────────────────────────────
    digest_schedule: str = "daily"  # hourly | daily | weekly | realtime
    notification_threshold: float = 0.7  # 相关性阈值
    max_articles_per_digest: int = 20

    created_at: datetime
    updated_at: datetime
```

---

### 2.2 信息源规划器 (SourcePlanner)

**职责**：根据用户查询，LLM 自主决定需要监控哪些信息源。

```python
class SourcePlanner:
    """LLM-driven source selection and strategy generation."""

    async def plan_sources(
        self,
        user_query: str,
        user_context: str | None,
        available_sources: list[BaseSource],
    ) -> SourceStrategy:
        """
        输入：用户自然语言查询 + 可用源列表
        输出：结构化的信息源策略

        LLM Prompt 示例：
        ---
        你是一个信息源规划专家。用户想要监控："{user_query}"

        可用信息源：
        - RSS: BBC News, Al Jazeera, Guardian, Reuters, ...
        - 社交媒体: Reddit (r/worldnews, r/geopolitics), Telegram, ...
        - 平台: rss, reddit, telegram, youtube, bluesky, mastodon

        请分析并输出 JSON 策略：
        1. 提取关键实体和主题
        2. 推荐最相关的信息源（按优先级分级）
        3. 建议关键词和过滤条件
        4. 推荐更新频率

        输出格式：
        {
          "entities": [...],
          "topics": [...],
          "keywords": [...],
          "sources": {
            "priority_high": [...],
            "priority_medium": [...],
            "priority_low": [...]
          },
          "platforms": [...],
          "languages": [...],
          "update_frequency": "hourly",
          "reasoning": "选择这些源的原因..."
        }
        ---
        """
        prompt = self._build_planning_prompt(user_query, user_context, available_sources)
        response = await self.llm_client.chat(prompt)
        strategy = self._parse_strategy(response)
        return strategy

    async def adjust_strategy(
        self,
        subscription: SmartSubscription,
        recent_articles: list[Article],
        user_feedback: dict | None,
    ) -> SourceStrategy:
        """
        根据实际效果动态调整策略。

        LLM Prompt 示例：
        ---
        当前策略运行了 24 小时，收集到 {len(recent_articles)} 篇文章。

        用户反馈：{user_feedback}

        文章质量分析：
        - 高相关性: {high_relevance_count}
        - 中相关性: {medium_relevance_count}
        - 低相关性: {low_relevance_count}

        请分析并调整策略：
        1. 哪些源表现好？应该提高权重
        2. 哪些源噪音多？应该降低权重或移除
        3. 是否需要添加新的源？
        4. 关键词是否需要调整？

        输出调整后的策略 JSON。
        ---
        """
        pass
```

---

### 2.3 智能匹配器 (SmartMatcher)

**职责**：使用 LLM 判断文章与订阅的相关性，支持复杂语义理解。

```python
class SmartMatcher:
    """LLM-powered article relevance matching."""

    async def match_articles(
        self,
        subscription: SmartSubscription,
        articles: list[Article],
    ) -> list[MatchedArticle]:
        """
        批量匹配文章与订阅。

        优化策略：
        1. 第一轮：关键词快速过滤（SQL LIKE / FTS）
        2. 第二轮：LLM 语义匹配（批量处理，每批 20-40 篇）
        3. 第三轮：交叉验证与去重
        """
        # 第一轮：关键词预筛选
        strategy = json.loads(subscription.analysis_strategy)
        keywords = strategy.get("keywords", [])
        candidates = self._keyword_filter(articles, keywords)

        # 第二轮：LLM 语义匹配
        matched = []
        for batch in self._batch(candidates, size=30):
            scores = await self._llm_batch_match(subscription, batch)
            matched.extend([
                MatchedArticle(
                    article=article,
                    relevance_score=score,
                    match_reason=reason,
                )
                for article, score, reason in scores
                if score >= subscription.notification_threshold
            ])

        return matched

    async def _llm_batch_match(
        self,
        subscription: SmartSubscription,
        articles: list[Article],
    ) -> list[tuple[Article, float, str]]:
        """
        LLM Prompt 示例：
        ---
        用户订阅："{subscription.user_query}"
        关注实体：{entities}
        关注主题：{topics}

        请评估以下文章的相关性（0.0-1.0）：

        [1] 标题: {article.title}
            来源: {article.agency}
            摘要: {article.summary[:200]}

        [2] ...

        输出 JSON 数组：
        [
          {
            "article_id": 1,
            "relevance_score": 0.85,
            "reason": "直接讨论美伊核协议谈判进展",
            "key_entities": ["美国", "伊朗", "核协议"],
            "sentiment": "neutral"
          },
          ...
        ]
        ---
        """
        pass
```

---

### 2.4 综合分析引擎 (AnalysisEngine)

**职责**：跨源综合分析，构建事件时间线，识别趋势。

```python
class AnalysisEngine:
    """Multi-source cross-validation and trend analysis."""

    async def analyze_topic(
        self,
        subscription: SmartSubscription,
        matched_articles: list[MatchedArticle],
        time_window: timedelta,
    ) -> TopicAnalysis:
        """
        综合分析一个主题的多源信息。

        分析维度：
        1. 事件时间线：按时间排序，识别关键节点
        2. 多源交叉验证：同一事件的不同报道
        3. 立场分析：不同媒体的观点差异
        4. 趋势预测：基于历史数据预测走向
        5. 关键人物/机构：提取核心参与者
        """
        # 按时间聚类
        clusters = self._temporal_clustering(matched_articles)

        # LLM 综合分析
        analysis = await self._llm_comprehensive_analysis(
            subscription, clusters, time_window,
        )

        return TopicAnalysis(
            timeline=analysis["timeline"],
            key_events=analysis["key_events"],
            trends=analysis["trends"],
            stance_analysis=analysis["stance_analysis"],
            predictions=analysis["predictions"],
            confidence=analysis["confidence"],
        )

    async def _llm_comprehensive_analysis(
        self,
        subscription: SmartSubscription,
        clusters: list[ArticleCluster],
        time_window: timedelta,
    ) -> dict:
        """
        LLM Prompt 示例：
        ---
        主题：{subscription.user_query}
        时间范围：过去 {time_window}

        信息源汇总：

        【事件 1】2026-03-01 10:00
        - BBC: "美国宣布对伊朗新一轮制裁"
        - Al Jazeera: "伊朗外长回应美国制裁：不会屈服"
        - Reddit r/worldnews: 讨论热度 1.2k upvotes

        【事件 2】2026-03-02 08:00
        - Guardian: "欧盟呼吁美伊恢复对话"
        - Telegram @bbcworld: "伊朗称愿意重启核谈判"

        请进行综合分析：

        1. **事件时间线**：梳理关键事件的因果关系
        2. **多源验证**：哪些信息得到多个独立源确认？
        3. **立场分析**：
           - 西方媒体视角
           - 中东媒体视角
           - 社交媒体舆论
        4. **趋势判断**：未来 7 天可能的发展方向
        5. **关键信号**：需要特别关注的指标

        输出结构化 JSON。
        ---
        """
        pass
```

---

### 2.5 智能摘要生成器 (SmartSummarizer)

**职责**：生成个性化、可操作的摘要报告。

```python
class SmartSummarizer:
    """Personalized digest generation."""

    async def generate_digest(
        self,
        subscription: SmartSubscription,
        analysis: TopicAnalysis,
        matched_articles: list[MatchedArticle],
    ) -> Digest:
        """
        生成智能摘要。

        摘要结构：
        1. 执行摘要（3-5 句话）
        2. 关键事件（按重要性排序）
        3. 趋势分析
        4. 行动建议（如果适用）
        5. 相关文章链接（Top 10）
        """
        prompt = f"""
        为用户生成关于"{subscription.user_query}"的智能摘要。

        分析结果：
        {json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2)}

        用户偏好：
        - 语言: {subscription.user.language}
        - 详细程度: {subscription.analysis_strategy.get('analysis_depth')}

        生成摘要，包含：
        1. 【一句话总结】最重要的信息
        2. 【关键进展】过去 24 小时的核心事件（3-5 条）
        3. 【趋势分析】未来可能的走向
        4. 【需要关注】值得警惕的信号
        5. 【推荐阅读】最重要的 5 篇文章

        风格：简洁、客观、可操作。
        """

        content = await self.llm_client.chat(prompt)

        return Digest(
            user_id=subscription.user_id,
            subscription_id=subscription.id,
            title=f"{subscription.name} - {datetime.now().strftime('%Y-%m-%d')}",
            content=content,
            article_count=len(matched_articles),
            generated_at=datetime.now(timezone.utc),
        )
```

---

## 三、数据库模型扩展

### 3.1 新增表

```sql
-- 智能订阅表
CREATE TABLE smart_subscriptions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    name VARCHAR(128) NOT NULL,
    user_query TEXT NOT NULL,
    user_context TEXT,
    analysis_strategy TEXT NOT NULL,  -- JSON
    source_weights TEXT,              -- JSON
    is_active BOOLEAN DEFAULT 1,
    auto_adjust BOOLEAN DEFAULT 1,
    last_strategy_update TIMESTAMP,
    last_analysis_at TIMESTAMP,
    digest_schedule VARCHAR(32) DEFAULT 'daily',
    notification_threshold FLOAT DEFAULT 0.7,
    max_articles_per_digest INTEGER DEFAULT 20,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 匹配文章表（扩展）
CREATE TABLE smart_matched_articles (
    id INTEGER PRIMARY KEY,
    smart_subscription_id INTEGER NOT NULL,
    article_id INTEGER NOT NULL,
    relevance_score FLOAT NOT NULL,
    match_reason TEXT,
    key_entities TEXT,  -- JSON: ["美国", "伊朗"]
    sentiment VARCHAR(32),  -- positive | neutral | negative
    matched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (smart_subscription_id) REFERENCES smart_subscriptions(id) ON DELETE CASCADE,
    FOREIGN KEY (article_id) REFERENCES articles(id) ON DELETE CASCADE,
    UNIQUE(smart_subscription_id, article_id)
);

-- 主题分析缓存表
CREATE TABLE topic_analyses (
    id INTEGER PRIMARY KEY,
    smart_subscription_id INTEGER NOT NULL,
    analysis_period_start TIMESTAMP NOT NULL,
    analysis_period_end TIMESTAMP NOT NULL,
    timeline TEXT NOT NULL,  -- JSON
    key_events TEXT NOT NULL,  -- JSON
    trends TEXT,  -- JSON
    stance_analysis TEXT,  -- JSON
    predictions TEXT,  -- JSON
    confidence FLOAT,
    article_count INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (smart_subscription_id) REFERENCES smart_subscriptions(id) ON DELETE CASCADE
);
```

---

## 四、API 设计

### 4.1 创建智能订阅

```http
POST /api/smart-subscriptions
Content-Type: application/json

{
  "name": "美伊关系监控",
  "user_query": "我想关注美国和伊朗的关系，特别是核协议谈判和制裁相关的进展",
  "user_context": "我是国际关系研究者，需要全面了解双方立场",
  "digest_schedule": "daily",
  "notification_threshold": 0.75,
  "auto_adjust": true
}

Response 200:
{
  "id": 123,
  "name": "美伊关系监控",
  "analysis_strategy": {
    "entities": ["美国", "伊朗", "拜登", "哈梅内伊", "IAEA"],
    "topics": ["核协议", "制裁", "外交谈判", "中东局势"],
    "keywords": ["Iran", "US", "nuclear deal", "sanctions", "JCPOA"],
    "sources": {
      "priority_high": ["al_jazeera", "bbc_news", "guardian", "reuters"],
      "priority_medium": ["reddit_worldnews", "telegram_channels"],
      "priority_low": ["youtube_channels"]
    },
    "platforms": ["rss", "reddit", "telegram"],
    "languages": ["en", "ar"],
    "update_frequency": "hourly",
    "reasoning": "选择 Al Jazeera 和 BBC 因为它们对中东事务报道深入..."
  },
  "status": "active",
  "created_at": "2026-03-02T10:00:00Z"
}
```

### 4.2 获取智能摘要

```http
GET /api/smart-subscriptions/123/digest?period=24h

Response 200:
{
  "subscription_name": "美伊关系监控",
  "period": "2026-03-01 10:00 - 2026-03-02 10:00",
  "summary": {
    "headline": "美国宣布新一轮对伊制裁，伊朗表示愿意重启核谈判",
    "key_events": [
      {
        "time": "2026-03-01 10:00",
        "event": "美国财政部宣布对伊朗石油出口实施新制裁",
        "sources": ["bbc_news", "guardian", "reddit_worldnews"],
        "confidence": 0.95
      },
      {
        "time": "2026-03-02 08:00",
        "event": "伊朗外长称愿意在无前提条件下重启核谈判",
        "sources": ["al_jazeera", "telegram_channels"],
        "confidence": 0.88
      }
    ],
    "trends": {
      "short_term": "双方释放对话信号，但立场仍有较大分歧",
      "medium_term": "欧盟可能扮演调停角色",
      "signals_to_watch": ["IAEA 下周报告", "美国国务卿表态"]
    },
    "stance_analysis": {
      "western_media": "强调伊朗核计划威胁，支持制裁",
      "middle_east_media": "批评美国单边主义，呼吁对话",
      "social_media": "舆论分化，部分支持谈判，部分质疑伊朗诚意"
    }
  },
  "top_articles": [
    {
      "id": 12345,
      "title": "US imposes new sanctions on Iran's oil exports",
      "agency": "BBC News",
      "url": "https://...",
      "relevance_score": 0.95,
      "published_at": "2026-03-01T10:30:00Z"
    }
  ],
  "article_count": 47,
  "generated_at": "2026-03-02T10:05:00Z"
}
```

---

## 五、实施路线图

### Phase 1: 基础框架（2-3 周）
- [ ] 扩展数据库模型（SmartSubscription, SmartMatchedArticle, TopicAnalysis）
- [ ] 实现 SourcePlanner（LLM 驱动的源选择）
- [ ] 实现 SmartMatcher（语义匹配）
- [ ] 基础 API 端点

### Phase 2: 分析引擎（2-3 周）
- [ ] 实现 AnalysisEngine（多源交叉验证）
- [ ] 时间线构建
- [ ] 立场分析
- [ ] 趋势预测

### Phase 3: 智能摘要（1-2 周）
- [ ] SmartSummarizer 实现
- [ ] 个性化摘要模板
- [ ] 多语言支持

### Phase 4: 自适应优化（2-3 周）
- [ ] 策略自动调整
- [ ] 用户反馈循环
- [ ] A/B 测试框架
- [ ] 性能监控

### Phase 5: 高级功能（按需）
- [ ] 实时推送（WebSocket）
- [ ] 预警系统（突发事件检测）
- [ ] 知识图谱构建
- [ ] 多用户协作

---

## 六、技术要点

### 6.1 LLM 调用优化

```python
# 批量处理降低成本
async def batch_llm_calls(items: list, batch_size: int = 30):
    for batch in chunks(items, batch_size):
        yield await llm_client.chat(build_batch_prompt(batch))

# 缓存策略
@cache(ttl=3600)
async def get_source_strategy(user_query: str):
    return await source_planner.plan_sources(user_query)

# 流式输出（长摘要）
async def stream_digest(subscription_id: int):
    async for chunk in llm_client.stream_chat(prompt):
        yield chunk
```

### 6.2 成本控制

| 操作 | 频率 | 模型 | 预估成本/月 |
|------|------|------|------------|
| 源规划 | 1次/订阅创建 | GPT-4 | $0.10/订阅 |
| 策略调整 | 1次/周 | GPT-4 | $0.05/订阅/周 |
| 文章匹配 | 批量（30篇/次） | GPT-4o-mini | $0.001/批 |
| 综合分析 | 1次/天 | GPT-4 | $0.20/订阅/天 |
| 摘要生成 | 1次/天 | GPT-4 | $0.15/订阅/天 |

**单用户单订阅月成本**：约 $10-15（假设每日推送）

### 6.3 性能优化

- **关键词预筛选**：SQL FTS5 全文索引，减少 90% LLM 调用
- **增量分析**：只分析新文章，缓存历史分析结果
- **异步处理**：所有 LLM 调用异步化，支持并发
- **结果缓存**：相同查询 1 小时内复用结果

---

## 七、示例用例

### 用例 1：地缘政治监控
```
用户输入：我想关注俄乌冲突的最新进展
LLM 规划：
- 源：BBC, Al Jazeera, Guardian, Telegram (战地记者频道), Reddit r/ukraine
- 关键词：Ukraine, Russia, war, ceasefire, NATO
- 更新频率：每小时
- 分析重点：军事动态、外交进展、人道主义危机
```

### 用例 2：行业趋势追踪
```
用户输入：我想了解 AI 监管政策的全球动态
LLM 规划：
- 源：TechCrunch, Ars Technica, Reddit r/technology, Bluesky (AI 研究者)
- 关键词：AI regulation, EU AI Act, OpenAI, policy
- 更新频率：每日
- 分析重点：各国政策对比、行业反应、技术影响
```

### 用例 3：金融市场监控
```
用户输入：监控美联储货币政策对加密货币市场的影响
LLM 规划：
- 源：Financial Times, Bloomberg RSS, Reddit r/CryptoCurrency, Telegram (加密分析师)
- 关键词：Fed, interest rate, Bitcoin, crypto market
- 更新频率：实时（重要事件）+ 每日摘要
- 分析重点：政策解读、市场反应、相关性分析
```

---

## 八、风险与挑战

| 风险 | 缓解措施 |
|------|---------|
| LLM 成本过高 | 关键词预筛选 + 批量处理 + 缓存 |
| LLM 幻觉/错误 | 多源交叉验证 + 置信度评分 + 人工审核选项 |
| 信息过载 | 智能去重 + 相关性阈值 + 个性化过滤 |
| 实时性不足 | 分级推送（紧急/重要/常规） + WebSocket |
| 隐私合规 | 用户数据加密 + 可删除 + GDPR 合规 |

---

## 九、下一步行动

1. **立即开始**：实现 SmartSubscription 模型和基础 API
2. **原型验证**：用 1-2 个真实用例测试 SourcePlanner
3. **成本评估**：小规模运行 1 周，统计实际 LLM 调用成本
4. **用户测试**：邀请 5-10 个用户试用，收集反馈

---

**设计完成。是否开始实施 Phase 1？**
