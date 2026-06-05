"""全市场资金流向分析 V2 — 多数据源容错"""
import json, urllib.request, time, random
from datetime import datetime

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

def fetch(url, timeout=15, gbk=False):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.read().decode("gbk" if gbk else "utf-8")
    except Exception as e:
        return None

def fetch_json(url, timeout=15):
    raw = fetch(url, timeout)
    if raw is None: return None
    try: return json.loads(raw)
    except: return None

print("=" * 72)
print("  A股全市场资金流向分析")
print(f"  数据时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
print("=" * 72)

# ═══════════════════════════════════════════
# 1. 北向资金 (腾讯接口)
# ═══════════════════════════════════════════
print("\n📊 一、北向资金 (外资通过沪深股通)")
print("-" * 48)

# 东财北向历史
url = "https://push2his.eastmoney.com/api/qt/kamt.kline/get?secid=90.ATTibHistory&fields1=f1,f3&fields2=f2,f4,f5&klt=101&fqt=1&lmt=5"
d = fetch_json(url)
if d and d.get("data") and d["data"].get("klines"):
    rows = d["data"]["klines"]
    print("  近5日北向资金累计净流入 (亿元):")
    total_5d = 0
    for row in rows:
        parts = row.split(",")
        dt = parts[0]; net = float(parts[1])/10000
        total_5d += net
        bar = "█" * min(int(abs(net)/3), 30)
        tag = "←流入" if net > 0 else "→流出"
        print(f"    {dt}: {net:+8.1f}亿 {bar} {tag}")
    print(f"  5日累计: {total_5d:+.1f}亿")
    if total_5d > 50:
        print(f"  → 外资持续净流入，偏积极")
    elif total_5d < -50:
        print(f"  → 外资持续净流出，偏谨慎")
    else:
        print(f"  → 外资方向不明，观望态")
else:
    print("  ⚠️ 北向数据获取失败")

# 南向 (港股通)
url_south = "https://push2his.eastmoney.com/api/qt/kamt.kline/get?secid=90.ATTibHistory2&fields1=f1,f3&fields2=f2,f4,f5&klt=101&fqt=1&lmt=5"
d_south = fetch_json(url_south)
if d_south and d_south.get("data") and d_south["data"].get("klines"):
    rows_s = d_south["data"]["klines"]
    total_s = sum(float(r.split(",")[1])/10000 for r in rows_s)
    print(f"\n  南向资金 (内地→港股) 5日累计: {total_s:+.1f}亿")
    if total_s > 50:
        print(f"  → 内地资金持续南下抄底港股")

# ═══════════════════════════════════════════
# 2. 行业板块资金 (涨幅+资金流)
# ═══════════════════════════════════════════
print("\n📊 二、行业板块今日表现 (涨幅 + 主力资金)")
print("-" * 48)

url_ind = ("https://push2.eastmoney.com/api/qt/clist/get?"
           "pn=1&pz=10&po=1&np=1&fltt=2&invt=2&fid=f3&fs=m:90+t:2"
           "&fields=f2,f3,f4,f12,f14,f62,f184")
d_ind = fetch_json(url_ind)
if d_ind:
    items = d_ind.get("data",{}).get("diff",[])
    print(f"  {'行业':16s} {'涨幅':>7s} {'主力净流入(亿)':>12s} {'上涨/下跌':>8s}")
    print(f"  {'-'*16} {'-'*7} {'-'*12} {'-'*8}")
    for it in items[:8]:
        name = it.get("f14","")
        pct = it.get("f3",0)
        main_in = it.get("f62",0)/10000
        up = it.get("f184",0) or 0
        up_down = f"{up}"
        sign = "+" if main_in > 0 else ""
        print(f"  {name:16s} {pct:+7.2f}% {sign}{main_in:11.1f} {up_down:>8s}")

# 流出行业
url_ind2 = ("https://push2.eastmoney.com/api/qt/clist/get?"
            "pn=1&pz=8&po=0&np=1&fltt=2&invt=2&fid=f62&fs=m:90+t:2"
            "&fields=f2,f3,f4,f12,f14,f62,f184")
d_ind2 = fetch_json(url_ind2)
if d_ind2:
    items2 = d_ind2.get("data",{}).get("diff",[])
    print(f"\n  资金流出最多的行业:")
    for it in items2[:5]:
        name = it.get("f14","")
        pct = it.get("f3",0)
        main_in = it.get("f62",0)/10000
        if main_in < 0:
            print(f"  {name:16s} {pct:+7.2f}% {main_in:+11.1f}亿")

# ═══════════════════════════════════════════
# 3. 概念板块
# ═══════════════════════════════════════════
print("\n📊 三、概念板块热力图 (主力净流入TOP + 涨幅TOP)")
print("-" * 48)

url_conc = ("https://push2.eastmoney.com/api/qt/clist/get?"
            "pn=1&pz=10&po=1&np=1&fltt=2&invt=2&fid=f62&fs=m:90+t:3"
            "&fields=f2,f3,f4,f12,f14,f62,f104")
d_conc = fetch_json(url_conc)
if d_conc:
    items = d_conc.get("data",{}).get("diff",[])
    print(f"  {'概念':18s} {'涨幅':>7s} {'主力流入(亿)':>10s} {'涨跌比':>6s}")
    for it in items[:8]:
        name = it.get("f14","")
        pct = it.get("f3",0)
        main_in = it.get("f62",0)/10000
        up = it.get("f104",0)
        print(f"  {name:18s} {pct:+7.2f}% {main_in:+10.1f} {up:>6}")

# ═══════════════════════════════════════════
# 4. 融资融券
# ═══════════════════════════════════════════
print("\n📊 四、融资融券 (杠杆情绪)")
print("-" * 48)

url_rz = ("https://datacenter-web.eastmoney.com/api/data/v1/get?"
          "reportName=RPTA_WEB_OVERVIEW_MARGIN&columns=TRADE_DATE,FIN_BALANCE,MARGIN_BALANCE,FIN_BUY_AMT"
          "&sortColumns=TRADE_DATE&sortTypes=-1&pageSize=5")
d_rz = fetch_json(url_rz)
if d_rz and d_rz.get("result") and d_rz["result"].get("data"):
    rows = d_rz["result"]["data"]
    print(f"  {'日期':12s} {'融资余额(亿)':>12s} {'融券余额(亿)':>12s} {'融资买入(亿)':>12s}")
    for row in rows[:5]:
        dt = (row.get("TRADE_DATE",""))[:10]
        rz = row.get("FIN_BALANCE",0)/1e8
        rq = row.get("MARGIN_BALANCE",0)/1e8
        buy = row.get("FIN_BUY_AMT",0)/1e8
        print(f"  {dt:12s} {rz:>12.0f} {rq:>12.0f} {buy:>12.0f}")
    if len(rows) >= 2:
        chg = (rows[0].get("FIN_BALANCE",0)-rows[1].get("FIN_BALANCE",0))/1e8
        print(f"  较前日变化: {chg:+.0f}亿 {'←加杠杆' if chg>0 else '←降杠杆'}")

# ═══════════════════════════════════════════
# 5. 指数K线趋势 (技术面辅助)
# ═══════════════════════════════════════════
print("\n📊 五、主要指数近期趋势 (腾讯K线)")
print("-" * 48)

indices = {
    "sh000001": ("上证指数", "上证"),
    "sz399006": ("创业板指", "创业板"),
    "sh000688": ("科创50", "科创"),
    "sz399001": ("深证成指", "深证"),
}
for tk, (name, short) in indices.items():
    url_k = f"https://ifzq.gtimg.cn/appstock/app/fqkline/get?param={tk},day,,,5,qfq"
    d_k = fetch_json(url_k)
    if d_k:
        klines = d_k.get("data",{}).get(tk,{}).get("day",[]) or d_k.get("data",{}).get(tk,{}).get("qfqday",[])
        if klines and len(klines) >= 2:
            latest = float(klines[-1][2])
            prev = float(klines[-2][2])
            chg5 = (latest / float(klines[0][2]) - 1) * 100 if len(klines) >= 5 else 0
            print(f"  {name:8s}: 今收 {latest:.0f} | 5日涨跌 {chg5:+.1f}%")

# ═══════════════════════════════════════════
# 6. 综合研判
# ═══════════════════════════════════════════
print("\n" + "=" * 72)
print("🔍 资金面三层结构研判")
print("=" * 72)
print("""
  ┌──────────────────────────────────────────────────┐
  │ 第一层「北向/南向」→ 外资及跨市场资金的宏观态度    │
  │ 第二层「行业主力」→ 机构资金在行业间的轮动方向     │
  │ 第三层「融资融券」→ 散户杠杆情绪的热度            │
  └──────────────────────────────────────────────────┘
""")
