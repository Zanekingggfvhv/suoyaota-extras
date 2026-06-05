"""
调试登录流程
"""
import asyncio
import traceback
from twikit import Client

EMAIL = "zwang76335@gmail.com"
PASSWORD = "Zw19991226"

async def main():
    client = Client(language='zh-cn')
    
    print("🔐 正在登录 X ...")
    print(f"   Email: {EMAIL}")
    
    try:
        result = await client.login(
            auth_info_1=EMAIL,
            password=PASSWORD
        )
        print(f"登录返回: {result}")
        print(f"✅ 登录成功！")
        print(f"   User: {client.user}")
        if client.user:
            print(f"   Screen name: {client.user.screen_name}")
            print(f"   ID: {client.user.id}")
    except Exception as e:
        print(f"❌ 异常类型: {type(e).__name__}")
        print(f"   消息: {str(e)}")
        print(f"   完整 traceback:")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
