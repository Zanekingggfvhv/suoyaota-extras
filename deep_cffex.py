"""
深度 CFFEX 分析：逐个机构持仓变动明细 + 中信专项
"""
import sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from collections import defaultdict

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
CFFEX = "http://www.cffex.com.cn/sj/ccpm"
PRODUCTS = [("IF", "沪深300"), ("IH", "上证50"), ("IC", "中证500"), ("IM", "中证1000")]

def fetch_xml(product: str, date_str: str) -> str:
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    url = f"{CFFEX}/{dt.year}{dt.month:02d}/{dt.day:02d}/{product}.xml"
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": "http://www.cffex.com.cn/cn/ccpm.html",
        "X-Requested-With": "XMLHttpRequest",
    })
    return urllib.request.urlopen(req, timeout=15).read().decode("utf-8")

def prev_trading_day(date_str):
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    for _ in range(10):
        dt -= timedelta(days=1)
        if dt.weekday() < 5:
            return dt.strftime("%Y-%m-%d")

def parse_all_positions(xml_text, front_month_only=True):
    """返回 {member_name: {long, long_chg, short, short_chg}}"""
    root = ET.fromstring(xml_text)
    instruments = sorted({d.findtext("instrumentid","") for d in root.findall("data")})
    front_month = instruments[0] if instruments else None

    members = defaultdict(lambda: {"long": 0, "long_chg": 0, "short": 0, "short_chg": 0})

    for data in root.findall("data"):
        if front_month_only and data.findtext("instrumentid") != front_month:
            continue
        if int(data.findtext("rank", "999")) > 20:
            continue

        dtype = data.findtext("datatypeid", "")
        name = data.findtext("shortname", "")
        vol = int(float(data.findtext("volume", "0") or 0))
        var = int(float(data.findtext("varvolume", "0") or 0))

        if dtype == "2":  # long
            members[name]["long"] = vol
            members[name]["long_chg"] = var
        elif dtype == "0":  # short
            members[name]["short"] = vol
            members[name]["short_chg"] = var

    return dict(members), front_month

date_str = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
prev_date = prev_trading_day(date_str)

all_members = {}  # 汇总所有合约 member 活动
citic_detail = {}  # 中信在各合约的细节

print(f"{'='*80}")
print(f"  CFFEX 前20名会员持仓明细 — {date_str} (前一日: {prev_date})")
print(f"{'='*80}")

for code, cn_name in PRODUCTS:
    try:
        xml_today = fetch_xml(code, date_str)
        members_today, fm = parse_all_positions(xml_today)
        all_members[code] = members_today

        # 上一日对比
        try:
            xml_prev = fetch_xml(code, prev_date)
            members_prev, _ = parse_all_positions(xml_prev)
        except:
            members_prev = {}

        print(f"\n{'─'*80}")
        print(f"  {cn_name} ({code}) — 合约: {fm}")
        print(f"{'─'*80}")
        print(f"  {'会员简称':16s} {'多单':>8s} {'多变':>6s} {'空单':>8s} {'空变':>6s} {'净变动':>8s} {'偏多/空':>8s}")
        print(f"  {'─'*16} {'─'*8} {'─'*6} {'─'*8} {'─'*6} {'─'*8} {'─'*8}")

        # 按总持仓排名 (多+空)
        sorted_members = sorted(members_today.items(), 
                                key=lambda x: x[1]["long"] + x[1]["short"], reverse=True)

        citic_found = False
        for name, m in sorted_members:
            prev = members_prev.get(name, {})
            prev_long = prev.get("long", 0)
            prev_short = prev.get("short", 0)

            net_chg = m["long_chg"] - m["short_chg"]
            direction = "偏多" if net_chg > 0 else ("偏空" if net_chg < 0 else "中性")
            
            # 中信标记
            mark = "⚠️中信" if "中信" in name else ""
            
            print(f"  {name:16s} {m['long']:>8d} {m['long_chg']:>+5d}  {m['short']:>8d} {m['short_chg']:>+5d}  {net_chg:>+7d}  {direction:>6s}  {mark}")
            
            if "中信" in name:
                citic_found = True
                citic_detail[code] = {
                    "name": name,
                    "cn_name": cn_name,
                    "long": m["long"],
                    "short": m["short"],
                    "long_chg": m["long_chg"],
                    "short_chg": m["short_chg"],
                    "net_chg": net_chg,
                    "net_pos": m["long"] - m["short"],
                }

        if not citic_found:
            print(f"  → 中信期货未出现在 {code} 前20名")

    except Exception as e:
        print(f"\n  ❌ {code} 获取失败: {e}")

# ── 中信专项分析 ──
print(f"\n{'='*80}")
print(f"  中信期货专项分析")
print(f"{'='*80}")

if citic_detail:
    for code in ["IH", "IF", "IC", "IM"]:
        if code in citic_detail:
            d = citic_detail[code]
            net = d["net_pos"]
            net_dir = "净多" if net > 0 else "净空"
            chg_dir = "增多" if d["net_chg"] > 0 else "增空"
            print(f"  {d['cn_name']:8s} ({code}): 多{d['long']}手 / 空{d['short']}手 | "
                  f"{net_dir}{abs(net)}手 | 今日{chg_dir}{abs(d['net_chg'])}手")
else:
    print("  中信期货未出现在任何合约前20名中")

# ── 找出同步加/减仓的机构 ──
print(f"\n{'='*80}")
print(f"  机构联动分析 — 同向操作最多的机构")
print(f"{'='*80}")

# 统计每个机构在所有合约中的净变动方向
institution_direction = defaultdict(lambda: {"bull": 0, "bear": 0, "neutral": 0, "total_net": 0})

for code, members in all_members.items():
    for name, m in members.items():
        net = m["long_chg"] - m["short_chg"]
        institution_direction[name]["total_net"] += net
        if net > 100:
            institution_direction[name]["bull"] += 1
        elif net < -100:
            institution_direction[name]["bear"] += 1
        else:
            institution_direction[name]["neutral"] += 1

# 按参与合约数排名
active_inst = sorted(institution_direction.items(), 
                     key=lambda x: x[1]["bull"] + x[1]["bear"] + x[1]["neutral"], reverse=True)

print(f"\n  {'机构简称':20s} {'合约数':>6s} {'偏多':>6s} {'偏空':>6s} {'净变动':>10s} {'倾向'}")
print(f"  {'─'*20} {'─'*6} {'─'*6} {'─'*6} {'─'*10} {'─'*8}")
for name, d in active_inst:
    total = d["bull"] + d["bear"] + d["neutral"]
    if total < 2:
        continue
    if d["bull"] > d["bear"]:
        bias = "🟢偏多"
    elif d["bear"] > d["bull"]:
        bias = "🔴偏空"
    else:
        bias = "⚪中性"
    mark = " ⭐中信" if "中信" in name else ""
    print(f"  {name:20s} {total:>6d} {d['bull']:>6d} {d['bear']:>6d} {d['total_net']:>+9d}  {bias}{mark}")
