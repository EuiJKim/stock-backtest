"""폭락 때 행동이 결과를 얼마나 바꾸는지: 계속 적립 / 적립 멈춤 / 팔고 쉬기.

나스닥100 50 / 배당다우존스 50 과 나스닥100 단독 (2000-06~ 긴 표본, 배당은 DVY+IWD 이어 붙임), 월 167만원.
  계속      매달 적립, 팔지 않음
  멈춤      평가액이 원금보다 15% 넘게 낮으면 적립을 멈추고 현금(연 3%)에 모음. 원금 위로 돌아오면 모은 돈을 한 번에 투입
  팔고 쉬기 평가액이 원금보다 20% 넘게 낮으면 전부 팔아 현금으로. 나스닥100이 12개월 고점을 새로 쓰면 다시 산다
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import sim  # noqa: E402

M = 167.0
r = sim.r[["NDX", "DIV"]].dropna()
lvl = sim.NDX_LVL.reindex(r.index).values
pos0 = sim.NDX_LVL.index.get_indexer(r.index)


def simulate(i0, H, rule, rp_all):
    v = cash = paid = 0.0; out = False; worst = 0.0
    for t in range(i0, i0 + H):
        paid += M
        p = sim.NDX_LVL.values
        ndx_high = p[pos0[t] - 1] >= p[pos0[t] - 13:pos0[t] - 1].max()   # 지난달 말이 12개월 고점
        ratio = (v + cash) / (paid - M) - 1 if paid > M else 0
        if rule == "멈춤":
            if ratio < -.15:
                cash += M
            else:
                v += M + cash; cash = 0
        elif rule == "팔고 쉬기":
            if not out and ratio < -.20:
                cash += v; v = 0; out = True
            if out and ndx_high:
                v += cash; cash = 0; out = False
            if out:
                cash += M
            else:
                v += M
        else:
            v += M
        v *= 1 + rp_all[t]; cash *= 1 + .03 / 12
        worst = min(worst, (v + cash) / paid - 1)
    return v + cash, paid, worst


for wname, rp_all in {"나스닥50/배당50": r.mean(axis=1).values, "나스닥100 단독": r["NDX"].values}.items():
    for H in [36, 60, 120]:
        starts = range(0, len(r) - H + 1)
        res = {k: np.array([simulate(i, H, k, rp_all) for i in starts]) for k in ["계속", "멈춤", "팔고 쉬기"]}
        base = res["계속"][:, 0]
        rows = {}
        for k, a in res.items():
            f = a[:, 0]; p = a[0, 1]
            rows[k] = {"중간": np.median(f), "하위10%": np.percentile(f, 10), "최악": f.min(), "원금미달%": (f < p).mean() * 100,
                       "계속보다 나쁜 구간%": (f < base - 1e-6).mean() * 100, "평균 차이(만원)": (f - base).mean()}
        print(f"\n## {wname} / {H//12}년 적립, 역사 2000-06~ 구간 {len(base)}개, 원금 {M*H:,.0f}")
        print(pd.DataFrame(rows).T.round(1).to_string())
        # 닷컴·금융위기 같은 나쁜 구간만
        for era, (a_, b_) in {"2000~2002 시작": ("2000-06", "2002-12"), "2007~2008 시작": ("2007-01", "2008-12")}.items():
            sel = (r.index[:len(base)] >= a_) & (r.index[:len(base)] <= b_)
            print(f"  {era} ({sel.sum()}개) 평균 금액:", {k: round(float(a[sel, 0].mean())) for k, a in res.items()})
