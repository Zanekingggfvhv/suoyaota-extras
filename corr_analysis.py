"""
513130 (恒生科技ETF) vs QQQ (纳斯达克100 ETF) 相关性分析
"""
import sys, json, urllib.request
from datetime import datetime
from io import StringIO
import pandas as pd
import numpy as np

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

print("=" * 65)
print("  513130 (恒生科技ETF) vs QQQ (纳斯达克100 ETF)")
print("  相关性分析")
print("=" * 65)

# ────────────────────────────────────────
# 1. 513130 — 腾讯财经日K (不封IP)
# ────────────────────────────────────────
print("\n📊 获取 513130 日线 (腾讯财经)...")
url_tx = "https://ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh513130,day,,,500,qfq"
req = urllib.request.Request(url_tx, headers={"User-Agent": UA})
r = urllib.request.urlopen(req, timeout=15)
data = json.loads(r.read().decode())
klines = data["data"]["sh513130"].get("day") or data["data"]["sh513130"].get("qfqday")
records = [{"date": k[0], "close": float(k[2])} for k in klines]
df1 = pd.DataFrame(records)
df1["date"] = pd.to_datetime(df1["date"])
df1.set_index("date", inplace=True)
df1.sort_index(inplace=True)
print(f"  513130: {len(df1)} 条, {df1.index[0].date()} ~ {df1.index[-1].date()}")
print(f"  最新收盘: {df1['close'].iloc[-1]:.3f} 元")

# ────────────────────────────────────────
# 2. QQQ — Yahoo Finance v8
# ────────────────────────────────────────
print("\n📊 获取 QQQ 日线 (Yahoo Finance)...")
url_yf = "https://query1.finance.yahoo.com/v8/finance/chart/QQQ?range=2y&interval=1d"
req = urllib.request.Request(url_yf, headers={"User-Agent": UA, "Accept": "application/json"})
r = urllib.request.urlopen(req, timeout=15)
data = json.loads(r.read().decode())
result = data["chart"]["result"][0]
timestamps = result["timestamp"]
closes = result["indicators"]["quote"][0]["close"]
records2 = []
for ts, cl in zip(timestamps, closes):
    if cl is not None:
        records2.append({"date": datetime.fromtimestamp(ts).date(), "close": float(cl)})
df2 = pd.DataFrame(records2)
df2["date"] = pd.to_datetime(df2["date"])
df2.set_index("date", inplace=True)
df2.sort_index(inplace=True)
print(f"  QQQ: {len(df2)} 条, {df2.index[0].date()} ~ {df2.index[-1].date()}")
print(f"  最新收盘: ${df2['close'].iloc[-1]:.2f}")

# ────────────────────────────────────────
# 3. 对齐
# ────────────────────────────────────────
print("\n🔗 对齐日期...")
s1 = df1["close"].rename("513130")
s2 = df2["close"].rename("QQQ")
merged = pd.concat([s1, s2], axis=1).dropna()
print(f"  重叠交易日: {len(merged)} 天 ({merged.index[0].date()} ~ {merged.index[-1].date()})")

if len(merged) < 20:
    print("  ❌ 重叠不足")
    sys.exit(1)

ret = merged.pct_change().dropna()

# ────────────────────────────────────────
# 4. 价格走势 (归一化起点=100)
# ────────────────────────────────────────
norm = merged / merged.iloc[0] * 100
print(f"\n  价格归一化 (起点=100):")
print(f"    513130: {norm['513130'].iloc[-1]:.1f}")
print(f"    QQQ:    {norm['QQQ'].iloc[-1]:.1f}")

# ────────────────────────────────────────
# 5. 核心指标
# ────────────────────────────────────────
print("\n" + "=" * 65)
print("📈 相关性分析（日收益率）")
print("=" * 65)

price_corr = merged["513130"].corr(merged["QQQ"])
r_pearson = ret["513130"].corr(ret["QQQ"])
r_spearman = ret["513130"].corr(ret["QQQ"], method="spearman")

print(f"  价格水平 Pearson r:     {price_corr:+.4f}")
print(f"  日收益率 Pearson r:     {r_pearson:+.4f}")
print(f"  日收益率 Spearman ρ:    {r_spearman:+.4f}")

# 60日滚动
w = 60
if len(ret) >= w:
    rc = ret["513130"].rolling(w).corr(ret["QQQ"]).dropna()
    print(f"\n  60日滚动相关性 (日收益):")
    print(f"    最新 ({rc.index[-1].date()}):  {rc.iloc[-1]:+.4f}")
    print(f"    均值:                       {rc.mean():+.4f}")
    print(f"    中位数:                     {rc.median():+.4f}")
    print(f"    范围:                       [{rc.min():+.4f}, {rc.max():+.4f}]")

# Beta
beta = ret.cov().loc["513130", "QQQ"] / ret["QQQ"].var()
vol1 = ret["513130"].std() * np.sqrt(252) * 100
vol2 = ret["QQQ"].std() * np.sqrt(252) * 100
sharpe1 = ret["513130"].mean() / ret["513130"].std() * np.sqrt(252)
sharpe2 = ret["QQQ"].mean() / ret["QQQ"].std() * np.sqrt(252)

print(f"\n  Beta (513130相对QQQ):  {beta:.4f}")
print(f"  年化波动率 513130:     {vol1:.1f}%")
print(f"  年化波动率 QQQ:        {vol2:.1f}%")
print(f"  年化 Sharpe 513130:    {sharpe1:+.3f}")
print(f"  年化 Sharpe QQQ:       {sharpe2:+.3f}")

# ────────────────────────────────────────
# 6. 分年度
# ────────────────────────────────────────
print("\n" + "=" * 65)
print("📅 分年度分析")
print("=" * 65)
ret["year"] = ret.index.year
for yr in sorted(ret["year"].unique()):
    d = ret[ret["year"] == yr]
    if len(d) >= 30:
        rc_y = d["513130"].corr(d["QQQ"])
        r1 = (1+d["513130"]).prod()-1
        r2 = (1+d["QQQ"]).prod()-1
        v1 = d["513130"].std() * np.sqrt(252) * 100
        v2 = d["QQQ"].std() * np.sqrt(252) * 100
        print(f"  {yr}: r={rc_y:+.4f}  513130={r1*100:+6.1f}% (vol={v1:.0f}%)  QQQ={r2*100:+6.1f}% (vol={v2:.0f}%)  n={len(d)}")

# ────────────────────────────────────────
# 7. 不同窗口
# ────────────────────────────────────────
print("\n" + "=" * 65)
print("📅 不同时间窗口日收益相关性")
print("=" * 65)
for lbl, days in [("近1月", 22), ("近3月", 66), ("近6月", 126), ("近1年", 252)]:
    if len(ret) >= days:
        sub = ret.iloc[-days:]
        r_sub = sub["513130"].corr(sub["QQQ"])
        print(f"  {lbl:6s} ({days:3d}日): r={r_sub:+.4f}")

# ────────────────────────────────────────
# 8. 解读
# ────────────────────────────────────────
print("\n" + "=" * 65)
print("💡 解读")
print("=" * 65)
ar = abs(r_pearson)
if ar < 0.3: s = "弱"
elif ar < 0.5: s = "中等偏弱"
elif ar < 0.7: s = "中等"
elif ar < 0.85: s = "较强"
else: s = "强"
d = "正" if r_pearson > 0 else "负"
print(f"  📌 整体日收益率: **{s}{d}相关** (r={r_pearson:.3f})")
print()
print(f"  513130 (华泰柏瑞恒生科技ETF/QDII):")
print(f"    → 跟踪恒生科技指数，成分股为港股中国科技龙头")
print(f"    → 腾讯、阿里巴巴、美团、小米、京东、网易、快手、联想等")
print()
print(f"  QQQ (Invesco QQQ Trust):")
print(f"    → 跟踪纳斯达克100指数，成分股为美股科技龙头")
print(f"    → 苹果、微软、英伟达、亚马逊、Meta、谷歌、博通、特斯拉等")
print()
print(f"  联动因素: 全球科技周期共振、AI/半导体赛道同步、")
print(f"            全球风险偏好联动、美联储政策影响全球估值")
print(f"  分化因素: 中国监管/产业政策、中美地缘/关税、人民币汇率、")
print(f"            港股流动性环境、中国宏观周期与美国不同步")
print(f"  当前滚动相关性（60日）: {rc.iloc[-1]:+.3f}")
