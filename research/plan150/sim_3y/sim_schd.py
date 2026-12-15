"""SCHD 기준 3년 적립 시뮬레이션.

SCHD 월별 시세가 없어, DVY 월 수익률을 해마다 같은 비율로 보정해 그 해 SCHD 실제 총수익률과 같아지게 만든다.
(연도별 SCHD 수익률은 research/plan150/schd/compare.py 의 표, 2012~2026-12-11)
월 안의 흐름은 DVY 모양을 따르므로 월 단위 낙폭은 실제 SCHD와 다를 수 있다.

표본 두 가지
  S  2012-01 ~ : SCHD 보정값 (닷컴 붕괴·금융위기 없음, 나스닥 강세장 위주)
  L  2000-06 ~ : 긴 표본의 배당 열에 SCHD-DVY 평균 차이(연 +0.8%p, 2026 포함 +1.9%p)를 더함
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).parent))
import sim  # noqa: E402

sys.path.insert(0, str(Path(__file__).parents[1] / "schd"))
from compare import SCHD  # noqa: E402  (연도별 SCHD 총수익률)

base = sim.r.copy()
px = pq.read_table("data/plan150_raw/prices.parquet", columns=["date", "ticker", "adj_close"],
                   filters=[("ticker", "==", "DVY")]).to_pandas()
dvy = px.assign(date=pd.to_datetime(px["date"])).set_index("date")["adj_close"].sort_index().loc[:"2026-12-11"]
dvy_y = dvy.resample("YE").last().pct_change()
dvy_y.index = dvy_y.index.year

schd = base.loc["2012-01":].copy()
fac = {y: ((1 + SCHD[y]) / (1 + dvy_y[y])) ** (1 / 12) for y in SCHD}
schd["DIV"] = (1 + schd["DIV"]) * schd.index.year.map(fac).values - 1
dvy12 = base.loc["2012-01":].copy()
schd.to_csv("data/plan150/monthly_krw_3y_schd.csv")

def ann(s): return ((1 + s).prod() ** (12 / len(s)) - 1) * 100
print(f"표본 S {schd.index[0].date()} ~ {schd.index[-1].date()} {len(schd)}개월")
print(f"원화 연수익  SCHD보정 {ann(schd['DIV']):.1f}% / DVY {ann(dvy12['DIV']):.1f}% / 나스닥100 {ann(schd['NDX']):.1f}%")
print(f"월수익 상관(나스닥) SCHD보정 {schd['DIV'].corr(schd['NDX']):.2f} / DVY {dvy12['DIV'].corr(dvy12['NDX']):.2f}")

AB, C4, run, row, show = sim.AB, sim.C4, sim.run, sim.row, sim.show
grid = [0, .3, .4, .5, .6, .7, 1.0]
M, H = sim.M, sim.H


def with_data(df, fn):
    old = sim.r; sim.r = df
    try:
        return fn()
    finally:
        sim.r = old


samples = {
    "S 역사 2012~ SCHD": (schd, lambda: sim.hist(AB)),
    "S 역사 2012~ DVY (비교)": (dvy12, lambda: sim.hist(AB)),
    "S 가상 2012~ SCHD": (schd, lambda: sim.boot(AB)),
    "S 가상 2012~ SCHD, 나스닥 -5%p": (schd, lambda: sim.boot(AB, shift={"NDX": -.05})),
    "L 가상 2000~ 배당 +0.8%p": (base, lambda: sim.boot(AB, shift={"DIV": .008})),
    "L 가상 2000~ 배당 +1.9%p": (base, lambda: sim.boot(AB, shift={"DIV": .019})),
}
summary = {}
for name, (df, f) in samples.items():
    R, pre, _ = with_data(df, f)
    rows = {f"나스닥 {int(w*100)}": row(run(R, [w, 1 - w])) for w in grid}
    show(f"A. 나스닥 비중별 / {name} / 경로 {len(R):,}개", rows)
    summary[name] = rows

print("\n## A 요약: 비중별 하위10%가 가장 좋은 비중 / 원금미달확률이 가장 낮은 비중")
for name, rows in summary.items():
    d = pd.DataFrame(rows).T
    print(f"{name:32s} 하위10% 최고: {d['하위10%'].idxmax():8s}  원금미달 최저: {d['원금미달확률%'].idxmin():8s}  50/50 중간 {d.loc['나스닥 50','중간']:,.0f}")

alts = {"나스닥50/배당50": [.5, .5, 0, 0, 0], "나스닥60/배당40": [.6, .4, 0, 0, 0], "나스닥40/배당60": [.4, .6, 0, 0, 0],
        "나스닥45/배당45/현금10": [.45, .45, 0, 0, .1],
        "나스닥45/배당40/반도체15 (반도체 유지분 감안)": [.45, .4, .15, 0, 0],
        "예전 공격형": [.5, 0, .15, .25, .1]}
for name, f in {"S 역사 2012~ SCHD": lambda: sim.hist(C4), "S 가상 2012~ SCHD": lambda: sim.boot(C4)}.items():
    R, pre, _ = with_data(schd, f)
    show(f"A2. 다른 배분 / {name} / 경로 {len(R):,}개", {k: row(run(R, v)) for k, v in alts.items()})

methods = {"반반 납입만": dict(mode="fixed"), "지금 규칙 (5%p)": dict(mode="rule5"), "모자란 쪽부터": dict(mode="fill"),
           "+ 1년마다 팔아 맞춤": dict(mode="fill", period=12), "+ 분기마다 팔아 맞춤": dict(mode="fill", period=3),
           "+ 5%p 벗어나면 팔아 맞춤": dict(mode="fill", band=.05)}
R, pre, _ = with_data(schd, lambda: sim.boot(AB))
out = {}
for k, kw in methods.items():
    o = run(R, [.5, .5], **kw); d = row(o)
    out[k] = {"중간": d["중간"], "하위10%": d["하위10%"], "원금미달확률%": d["원금미달확률%"], "매도 횟수": o["sells"].mean()}
show("B. 리밸런싱 방식 / S 가상 2012~ SCHD", out, 1)

out = {}
for k, kw in {"반반 고정": {}, "-30% 이하 60/40 (지금 규칙)": dict(crash=(-.30, [.6, .4])),
              "-20% 이하 60/40": dict(crash=(-.20, [.6, .4]))}.items():
    o = run(R, [.5, .5], pre=pre, **kw); d = row(o)
    out[k] = {"중간": d["중간"], "하위10%": d["하위10%"], "원금미달확률%": d["원금미달확률%"], "발동 개월": o["crash_m"].mean()}
show("D. 폭락 매수 규칙 / S 가상 2012~ SCHD (지금 낙폭에서 출발)", out, 1)

R, pre, idx = with_data(schd, lambda: sim.hist(AB))
f50 = run(R, [.5, .5])["final"]
print(f"\n## 역사 2012~ SCHD 50/50: 구간 {len(R)}개, 최악 {f50.min():,.0f} ({idx[f50.argmin()]:%Y-%m} 시작), 최고 {f50.max():,.0f} ({idx[f50.argmax()]:%Y-%m} 시작)")
