"""
Serenity X Crawler — extract.py
从爬取的推文中提取交易相关的洞察，生成结构化摘要。

使用 LLM 提取：
- 交易逻辑 → 完整保留（入场/出场条件）
- 市场评论 → 摘要化方向性观点
- 图表/截图 → 描述形态+标注文字
- 个人观点/吐槽 → 有可操作性的保留，纯噪音丢弃

版权声明：从不存储原文全文（>200 字符的帖子只存摘要）
"""
import json
import os
from datetime import datetime, timezone
from typing import Optional


def extract_insights(tweet_data: dict) -> Optional[dict]:
    """
    从单条推文中提取交易洞察。

    参数:
        tweet_data: 包含推文文本、时间、互动数据的字典

    返回:
        结构化摘要字典，或 None（如果推文无可提取内容）
    """
    text = tweet_data.get("text", "") or tweet_data.get("rawContent", "")
    if not text:
        return None

    tweet_id = tweet_data.get("id", "")
    created_at = tweet_data.get("created_at", "")
    likes = tweet_data.get("favorite_count", 0) or tweet_data.get("like_count", 0)
    retweets = tweet_data.get("retweet_count", 0)
    replies = tweet_data.get("reply_count", 0)

    # 基本分类规则（基于关键词）
    categories = []
    assets_mentioned = []
    key_phrases = []
    direction = "neutral"
    timeframe = "swing"
    confidence_words = []

    # 检测资产
    asset_keywords = {
        "BTC": ["btc", "bitcoin", "比特币", "大饼"],
        "ETH": ["eth", "ethereum", "以太坊", "以太"],
        "SOL": ["sol", "solana"],
        "A股": ["a股", "上证", "沪深", "大盘", "股市"],
        "美股": ["美股", "标普", "nasdaq", "sp500"],
        "黄金": ["黄金", "gold"],
    }
    text_lower = text.lower()
    for asset, keywords in asset_keywords.items():
        if any(kw in text_lower for kw in keywords):
            assets_mentioned.append(asset)

    # 检测方向
    bullish_words = ["看多", "买入", "做多", "抄底", "牛市", "反弹", "突破", "bullish", "buy", "long", "moon", "涨"]
    bearish_words = ["看空", "卖出", "做空", "逃顶", "熊市", "下跌", "跌破", "bearish", "sell", "short", "dump", "跌"]

    if any(w in text_lower for w in bullish_words):
        direction = "bullish"
    elif any(w in text_lower for w in bearish_words):
        direction = "bearish"

    # 检测置信度词
    confidence_levels = {
        "high": ["确信", "确定", "一定", "definitely", "certainly", "absolutely", "必然"],
        "medium": ["可能", "或许", "大概", "probably", "likely", "maybe", "关注"],
        "low": ["怀疑", "不确定", "可能不", "unsure", "不确定", "doubt"],
    }
    for level, words in confidence_levels.items():
        if any(w in text_lower for w in words):
            confidence_words.append(level)

    # 检测时间框架
    timeframe_keywords = {
        "intraday": ["日内", "今天", "今曰", "短线", "小时", "分钟", "today", "hourly"],
        "swing": ["波段", "几日", "这周", "swing", "几天", "本周"],
        "position": ["仓位", "持有", "持仓", "长线", "长期", "hold", "position"],
        "macro": ["宏观", "季度", "年", "cycle", "周期", "macro"],
    }
    for tf, keywords in timeframe_keywords.items():
        if any(kw in text_lower for kw in keywords):
            timeframe = tf
            break

    # 检测类别
    category_keywords = {
        "macro": ["宏观", "美联储", "利率", "通胀", "经济", "fed", "inflation", "gdp"],
        "technical": ["支撑", "阻力", "突破", "趋势线", "均线", "形态", "rsi", "macd", "支撑位", "阻力位"],
        "fundamental": ["基本面", "估值", "财报", "市盈率", "pe", "业绩", "价值"],
        "sentiment": ["情绪", "恐惧", "贪婪", "fear", "greed", "恐慌", "fomo"],
        "onchain": ["链上", "链上数据", "地址", "持币", "流入", "流出", "持仓量", "oi"],
        "event": ["公告", "新闻", "消息", "会议", "news", "announcement", "事件"],
    }
    for cat, keywords in category_keywords.items():
        if any(kw in text_lower for kw in keywords):
            categories.append(cat)
    if not categories:
        categories.append("general")

    # 提取关键短语（包含关键词的短句）
    for keyword in ["突破", "支撑", "阻力", "买入", "卖出", "看多", "看空", "关注"]:
        if keyword in text:
            idx = text.find(keyword)
            start = max(0, idx - 10)
            end = min(len(text), idx + 20)
            phrase = text[start:end].strip()
            if phrase not in key_phrases:
                key_phrases.append(phrase)

    # 生成摘要
    if len(text) <= 200:
        summary = text  # 短文本保留原文
    else:
        # 提取关键句作为摘要
        summary = _auto_summarize(text, assets_mentioned, direction)

    return {
        "id": f"tweet_{tweet_id}" if tweet_id else None,
        "author": None,  # 由调用者填充
        "timestamp": created_at,
        "summary": summary,
        "categories": categories,
        "assets_mentioned": assets_mentioned,
        "direction": direction,
        "confidence_words": confidence_words,
        "timeframe": timeframe,
        "key_phrases": key_phrases,
        "original_length": len(text),
        "engagement": {
            "likes": likes,
            "reposts": retweets,
            "replies": replies,
        },
    }


def _auto_summarize(text: str, assets: list, direction: str) -> str:
    """
    自动生成推文摘要（非 LLM 版本）。
    提取包含资产或方向关键词的句子。
    """
    import re

    # 按句子分割
    sentences = re.split(r'[。！？\n.!?]', text)
    
    key_sentences = []
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        
        # 优先选择包含资产或方向词的句子
        if assets:
            if any(asset.lower() in sent.lower() for asset in assets):
                key_sentences.append(sent)
                continue
        
        if direction != "neutral":
            dir_words = {"bullish": ["看多", "买入", "涨", "bullish", "buy", "long"],
                         "bearish": ["看空", "卖出", "跌", "bearish", "sell", "short"]}
            if any(w in sent.lower() for w in dir_words.get(direction, [])):
                key_sentences.append(sent)
                continue
    
    if not key_sentences:
        # 取前两个句子
        key_sentences = [s for s in sentences if s.strip()][:2]
    
    summary = "；".join(key_sentences)
    if len(summary) > 150:
        summary = summary[:147] + "..."
    
    return summary


def process_tweets(tweets: list, author: str) -> list:
    """
    批量处理推文列表，提取洞察。

    参数:
        tweets: 推文字典列表
        author: 作者用户名（如 "Mimiwftt"）

    返回:
        结构化摘要列表
    """
    abstracts = []
    for tweet in tweets:
        insight = extract_insights(tweet)
        if insight:
            insight["author"] = f"@{author}"
            abstracts.append(insight)
    return abstracts


def save_abstracts(abstracts: list, username: str, month: str = None):
    """
    保存摘要到抽象存储。

    参数:
        abstracts: 摘要列表
        username: 用户名
        month: 月份 (YYYY-MM)，默认当前月
    """
    if not month:
        month = datetime.now().strftime("%Y-%m")
    
    store_dir = os.path.join(os.path.dirname(__file__), "abstracts", month)
    os.makedirs(store_dir, exist_ok=True)
    
    filepath = os.path.join(store_dir, f"{username}.json")
    
    # 加载已有数据
    existing = []
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            existing_data = json.load(f)
            existing = existing_data.get("abstracts", [])
    
    # 去重
    existing_ids = {a.get("id") for a in existing if a.get("id")}
    new_abstracts = [a for a in abstracts if a.get("id") not in existing_ids]
    
    if not new_abstracts:
        print(f"  ℹ 没有新的摘要需要保存")
        return
    
    all_abstracts = existing + new_abstracts
    output = {
        "month": month,
        "username": f"@{username}",
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "post_count": len(all_abstracts),
        "abstracts": all_abstracts,
    }
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    print(f"  ✅ 保存 {len(new_abstracts)} 条新摘要到 {filepath}")
    print(f"     总计 {len(all_abstracts)} 条摘要")
