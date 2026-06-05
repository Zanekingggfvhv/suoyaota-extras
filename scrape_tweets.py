"""
使用 twikit 抓取 X (Twitter) 用户推文
"""
import asyncio
import json
from twikit import Client

USERNAME = "Mimiwftt"
MAX_TWEETS = 200  # 先试 200 条
OUTPUT_FILE = "tweets_output.json"

async def main():
    client = Client(language='zh-cn')
    
    # 尝试以访客模式访问公开推文
    print(f"正在以访客模式获取 @{USERNAME} 的推文...")
    
    try:
        # 获取用户信息
        user = await client.get_user_by_screen_name(USERNAME)
        print(f"用户: {user.name} (@{user.screen_name})")
        print(f"推文数: {user.statuses_count}, 关注者: {user.followers_count}")
        
        # 获取用户推文
        tweets = []
        batch = await user.get_tweets('Tweets', count=min(MAX_TWEETS, 40))
        tweets.extend(batch)
        print(f"已获取 {len(tweets)} 条推文...")
        
        # 继续翻页
        while len(tweets) < MAX_TWEETS:
            try:
                more = await batch.next()
                if not more:
                    print("没有更多推文了")
                    break
                tweets.extend(more)
                batch = more
                print(f"已获取 {len(tweets)} 条推文...")
            except Exception as e:
                print(f"翻页时出错: {e}")
                break
        
        # 格式化输出
        result = []
        for t in tweets:
            result.append({
                "id": getattr(t, 'id', None),
                "text": getattr(t, 'text', None) or getattr(t, 'full_text', None),
                "created_at": str(getattr(t, 'created_at', None)),
                "retweet_count": getattr(t, 'retweet_count', 0),
                "favorite_count": getattr(t, 'favorite_count', 0),
                "reply_count": getattr(t, 'reply_count', 0),
                "view_count": getattr(t, 'view_count', None),
                "lang": getattr(t, 'lang', None),
            })
        
        # 保存
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print(f"\n✓ 成功保存 {len(result)} 条推文到 {OUTPUT_FILE}")
        
        # 打印前几条
        for i, t in enumerate(result[:5]):
            print(f"\n--- 推文 #{i+1} ---")
            print(f"时间: {t['created_at']}")
            print(f"内容: {t['text'][:200]}...")
            
    except Exception as e:
        print(f"错误: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
