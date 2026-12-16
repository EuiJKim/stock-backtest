"""(1) 환헤지(H) 상품 대 환노출 상품  (2) 매달 사는 날짜의 차이.

(1) 환노출 = 원화 환산 수익. 환헤지 = 달러 수익 - 헤지 비용(연 1.5%p, 2.0%p 가정, 실제로는 한미 금리 차이로 바뀜).
    나스닥50 / 배당50 (배당은 DVY+IWD 이어 붙임, SCHD 보정 없음: 헤지 여부 비교에는 영향이 같다), 월 167만원.
(2) 일별 원화 가격으로 매달 1번째·10번째·15번째(근처)·마지막 거래일에 산다.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import sim  # noqa: E402

M = 167.0
u = pd.read_csv("data/plan150/universe_krw.csv", index_col=0, parse_dates=True).ffill()
fx_m = u["달러현금(환율)"].resample("ME").last()
fxr = fx_m.pct_change().reindex(sim.r.index)
r = sim.r[["NDX", "DIV"]].dropna()
fxr = fxr.reindex(r.index)
usd = (1 + r).div(1 + fxr, axis=0) - 1
print(f"표본 {r.index[0]:%Y-%m} ~ {r.index[-1]:%Y-%m} {len(r)}개월")
print(f"원/달러 {fx_m.reindex(r.index).iloc[0]:.0f} → {fx_m.iloc[-1]:.0f}, 연 {((fx_m.iloc[-1]/fx_m.reindex(r.index).iloc[0])**(12/len(r))-1)*100:.1f}%")
print("환율 월변동과 나스닥(달러) 상관:", round(fxr.corr(usd["NDX"]), 2), "/ 배당(달러):", round(fxr.corr(usd["DIV"]), 2))
print("연변동성% 원화:", (r.std() * np.sqrt(12) * 100).round(1).to_dict(), " 달러:", (usd.std() * np.sqrt(12) * 100).round(1).to_dict())

variants = {"환노출 (원화)": r.mean(axis=1)}
for c in [.015, .02]:
    variants[f"환헤지, 비용 연 {c*100:.1f}%p"] = usd.mean(axis=1) - c / 12
variants["절반 헤지 (비용 1.5%p)"] = (variants["환노출 (원화)"] + variants["환헤지, 비용 연 1.5%p"]) / 2
V = pd.DataFrame(variants)


def dca(x):
    v = np.zeros(len(x)); worst = np.zeros(len(x))
    for t in range(x.shape[1]):
        v = (v + M) * (1 + x[:, t]); worst = np.minimum(worst, v / (M * (t + 1)) - 1)
    return v, worst


for H in [36, 120]:
    rows = {}
    for k in V:
        X = np.lib.stride_tricks.sliding_window_view(V[k].values, H)
        f, w = dca(X)
        g = np.random.default_rng(7); s = g.integers(0, len(V), (20000, H // 6))
        idx = (s[:, :, None] + np.arange(6)).reshape(20000, H) % len(V)
        fb, wb = dca(V[k].values[idx])
        rows[k] = {"역사 중간": np.median(f), "역사 하위10%": np.percentile(f, 10), "역사 최악": f.min(),
                   "가상 중간": np.median(fb), "가상 하위10%": np.percentile(fb, 10),
                   "가상 도중최악 하위10%": np.percentile(wb, 10) * 100}
    print(f"\n## (1) {H//12}년 적립, 원금 {M*H:,.0f} (역사 구간 {len(X)}개, 가상 2만)")
    print(pd.DataFrame(rows).T.round(0).to_string())

# ---------- (2) 매수일 ----------
px = u[["나스닥100", "배당다우존스"]].loc["2004-01":].dropna()
mon = px.groupby(px.index.to_period("M"))
picks = {"첫 거래일": lambda g: g.iloc[0], "10번째 거래일": lambda g: g.iloc[min(9, len(g) - 1)],
         "15일 근처": lambda g: g.iloc[np.argmin(np.abs(g.index.day - 15))], "마지막 거래일": lambda g: g.iloc[-1]}
last = px.iloc[-1]
months = sorted(mon.groups)[:-1]          # 이번 달(진행 중)은 뺀다
res = {}
for k, f in picks.items():
    prices = pd.DataFrame([f(mon.get_group(m)) for m in months], index=months)
    units = (M / 2) / prices
    res[k] = units
print(f"\n## (2) 매수일 비교, 나스닥50/배당50, {months[0]} ~ {months[-1]} ({len(months)}개월)")
tot = {k: float((u_.sum() * last).sum()) for k, u_ in res.items()}
b = tot["첫 거래일"]
print("전체 기간 최종 금액(만원):", {k: round(v) for k, v in tot.items()}, " 첫 거래일 대비 %:", {k: round((v / b - 1) * 100, 2) for k, v in tot.items()})
for H in [36, 120]:
    diffs = {k: [] for k in res}
    for i in range(len(months) - H + 1):
        end_m = months[i + H - 1]
        end_px = mon.get_group(end_m).iloc[-1]
        vals = {k: float((u_.iloc[i:i + H].sum() * end_px).sum()) for k, u_ in res.items()}
        for k in res:
            diffs[k].append((vals[k] / vals["첫 거래일"] - 1) * 100)
    d = pd.DataFrame(diffs)
    print(f"  {H//12}년 구간 {len(d)}개, 첫 거래일 대비 % (평균 / 최소 / 최대 / 더 나은 비율):")
    for k in res:
        if k != "첫 거래일":
            print(f"    {k:10s} {d[k].mean():6.2f} / {d[k].min():6.2f} / {d[k].max():6.2f} / {(d[k] > 0).mean()*100:5.1f}%")
