"""금을 섞는 효과가 금 약세기(1980~2000)에도 유지됐는지, 1975년 이후 미국 주식(S&P500)+금으로 확인한다.

나스닥100은 1985년 이전 자료가 없어 S&P500(배당 포함)으로 대신한다. 달러 기준이다(원화 환율 자료가 짧다).
자료: github.com/datasets/s-and-p-500 (실러 월평균, 배당 포함), github.com/datasets/gold-prices (월평균).
둘 다 월평균 가격이라 월 변동이 실제보다 작게 나온다. 비교용으로만 쓴다.
"""
import os
import subprocess

import numpy as np
import pandas as pd

RAW = "data/plan150_raw"
SRC = {"spx.csv": "https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv",
       "gold_monthly.csv": "https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly.csv"}
os.makedirs(RAW, exist_ok=True)
for f, u in SRC.items():
    subprocess.run(["curl", "-sS", "--fail", "-m", "120", "-o", f"{RAW}/{f}", u], check=True)

s = pd.read_csv(f"{RAW}/spx.csv", parse_dates=["Date"]).set_index("Date")
s.index = s.index + pd.offsets.MonthEnd(0)
div = s["Dividend"].ffill()
spx = (s["SP500"] / s["SP500"].shift(1) - 1 + div / 12 / s["SP500"].shift(1))
g = pd.read_csv(f"{RAW}/gold_monthly.csv")
g.index = pd.to_datetime(g["Date"]) + pd.offsets.MonthEnd(0)
gold = g["Price"].astype(float).pct_change()
rate = s["Long Interest Rate"] / 100 / 12          # 10년물 금리로 현금 수익을 대신
r = pd.DataFrame({"SPX": spx, "GOLD": gold, "CASH": rate.shift(1)}).loc["1975-01":].dropna()
M = 1.0
print(f"표본 {r.index[0]:%Y-%m} ~ {r.index[-1]:%Y-%m} {len(r)}개월 (달러)")
print("연수익%:", (((1 + r).prod() ** (12 / len(r)) - 1) * 100).round(1).to_dict(), " 상관 SPX-GOLD", round(r.corr().iloc[0, 1], 2))
for a, b in [("1975", "1979"), ("1980", "1999"), ("2000", "2011"), ("2012", "2018"), ("2019", "2026")]:
    x = r.loc[a:b]
    print(f"  {a}~{b} 연수익%: S&P500 {((1+x.SPX).prod()**(12/len(x))-1)*100:5.1f}  금 {((1+x.GOLD).prod()**(12/len(x))-1)*100:5.1f}")

mixes = {"S&P500 100": [1, 0, 0], "S&P500 75 / 금 25": [.75, .25, 0], "S&P500 50 / 금 50": [.5, .5, 0]}


def dca(R, w):
    rp = R @ np.asarray(w, float)
    v = np.zeros(len(rp)); worst = np.zeros(len(rp))
    for t in range(rp.shape[1]):
        v = (v + M) * (1 + rp[:, t]); worst = np.minimum(worst, v / (M * (t + 1)) - 1)
    return v / (M * rp.shape[1]), worst      # 원금 대비 배수, 도중 최악


for H in [36, 120]:
    X = np.lib.stride_tricks.sliding_window_view(r.values, H, axis=0).transpose(0, 2, 1)
    starts = r.index[:len(X)]
    res = {k: dca(X, w) for k, w in mixes.items()}
    print(f"\n## {H//12}년 적립, 시작 시기별 (원금 대비 배수 중간 / 최악 / 원금 미달 비율 / 도중 최악 하위10%)")
    rows = {}
    for era, (a, b) in {"전체": ("1975", "2026"), "금 약세기 시작 1980~1995": ("1980", "1995"),
                        "1975~1979": ("1975", "1979"), "2000~2011": ("2000", "2011"), "2012~": ("2012", "2026")}.items():
        sel = (starts >= a) & (starts <= f"{b}-12-31")
        if not sel.any():
            continue
        for k, (f, wst) in res.items():
            rows[(era, k)] = {"구간 수": sel.sum(), "중간 배수": np.median(f[sel]), "최악 배수": f[sel].min(),
                              "원금미달%": (f[sel] < 1).mean() * 100, "도중최악 하위10%": np.percentile(wst[sel], 10) * 100}
        f0, f1 = res["S&P500 100"][0][sel], res["S&P500 75 / 금 25"][0][sel]
        rows[(era, "금 25 섞은 쪽이 나은 비율%")] = {"구간 수": sel.sum(), "중간 배수": (f1 > f0).mean() * 100}
    print(pd.DataFrame(rows).T.round(2).to_string())
