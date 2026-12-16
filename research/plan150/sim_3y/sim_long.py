"""월 적립 장기 투자 분석: 금 비중, 투자 기간(3~20년), ISA 세금, 도중 손실과 회복 기간.

입력: sim_alt.load() 의 원화 월 수익률 표 (2004-12~, 배당다우존스는 SCHD 보정)
계산: 매달 목표 비중으로 맞춘다고 보고(리밸런싱 방식 차이는 0.2% 이내였다) 경로를 한 번에 계산한다.
금액은 만원.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import sim  # noqa: E402
import sim_alt  # noqa: E402

M = 167.0
r = sim_alt.load().rename(columns={"배당다우존스(SCHD 보정)": "SCHD", "미국채10년": "UST", "금": "GOLD", "S&P500": "SPX"})
cols = ["NDX", "SCHD", "GOLD", "UST", "SPX", "CASH"]
r = r[cols]
pd.set_option("display.width", 220)


def paths(R, w):
    """R (경로, 개월, 자산), w 비중 → 매달 말 평가액 (경로, 개월), 누적 납입 (개월,)"""
    rp = R @ np.asarray(w, float)
    V = np.zeros(rp.shape)
    v = np.zeros(len(rp))
    for t in range(rp.shape[1]):
        v = (v + M) * (1 + rp[:, t])
        V[:, t] = v
    return V, M * np.arange(1, rp.shape[1] + 1)


def stats(V, paid):
    f = V[:, -1]; p = paid[-1]
    ratio = V / paid - 1
    under = ratio < 0
    # 가장 길게 원금 아래에 머문 연속 개월 수
    run_ = np.zeros(len(V)); best = np.zeros(len(V))
    for t in range(V.shape[1]):
        run_ = np.where(under[:, t], run_ + 1, 0); best = np.maximum(best, run_)
    return {"중간": np.median(f), "하위10%": np.percentile(f, 10), "상위10%": np.percentile(f, 90),
            "중간 배수": np.median(f) / p, "원금미달%": (f < p).mean() * 100,
            "도중 -10% 이상 볼 확률%": (ratio.min(1) <= -.10).mean() * 100,
            "도중 -20% 이상 볼 확률%": (ratio.min(1) <= -.20).mean() * 100,
            "원금 아래 최장(중간, 개월)": np.median(best), "원금 아래 최장(하위10%, 개월)": np.percentile(best, 90)}


def W(ndx=0, schd=0, gold=0, ust=0, spx=0, cash=0):
    return [ndx, schd, gold, ust, spx, cash]


def boot(H, shift=None, n=20000, seed=7):
    sim.r, sim.H, sim.N_BOOT = r, H, n
    R, _, _ = sim.boot(cols, shift=shift, seed=seed)
    return R


def hist(H):
    sim.r, sim.H = r, H
    R, _, _ = sim.hist(cols)
    return R


def show(title, d, dec=0):
    print("\n## " + title)
    print(pd.DataFrame(d).T.round(dec).to_string())


print(f"표본 {r.index[0].date()} ~ {r.index[-1].date()} {len(r)}개월, 월 {M:.0f}만원")
print("원화 연수익%:", (((1 + r).prod() ** (12 / len(r)) - 1) * 100).round(1).to_dict())

# ---------- 1. 금 비중 (나스닥 50 고정, 나머지 SCHD) ----------
for label, sh in [("금 수익률 그대로 (연 10.7%)", None), ("금 연 -3%p (약 7.7%)", {"GOLD": -.03}),
                  ("금 연 -6%p (약 4.7%, 물가 수준)", {"GOLD": -.06})]:
    R = boot(36, shift=sh)
    out = {f"금 {int(g*100)}": stats(*paths(R, W(.5, .5 - g, g))) for g in [0, .1, .15, .2, .25, .3, .5]}
    show(f"1. 금 비중별 3년 / {label}", {k: {c: v[c] for c in ["중간", "하위10%", "원금미달%", "도중 -10% 이상 볼 확률%"]} for k, v in out.items()})

# ---------- 2. 투자 기간 ----------
mixes = {"나스닥100": W(1), "나스닥50/SCHD50 (현재)": W(.5, .5), "나스닥50/SCHD25/금25": W(.5, .25, .25),
         "나스닥60/SCHD20/금20": W(.6, .2, .2), "나스닥40/SCHD30/금15/미국채15": W(.4, .3, .15, .15),
         "나스닥50/S&P500 50": W(.5, 0, 0, 0, .5)}
long = {}
for H in [36, 60, 120, 240]:
    for label, R in [("가상", boot(H)), ("가상, 금 -3%p·나스닥 -3%p", boot(H, shift={"GOLD": -.03, "NDX": -.03}))] + \
                    ([("역사", hist(H))] if H <= 120 else []):
        out = {k: stats(*paths(R, w)) for k, w in mixes.items()}
        long[(H, label)] = out
        show(f"2. {H//12}년 / {label} / 원금 {M*H:,.0f} / 경로 {len(R):,}개",
             {k: {c: v[c] for c in ["중간", "하위10%", "상위10%", "중간 배수", "원금미달%"]} for k, v in out.items()}, 1)

# ---------- 3. ISA 세금 (3년, 5년) ----------
for H in [36, 60]:
    R = boot(H)
    out = {}
    for k, w in mixes.items():
        V, paid = paths(R, w)
        g = np.median(V[:, -1]) - paid[-1]
        out[k] = {"중간 수익": g, "ISA 일반형 세금": max(g - 200, 0) * .099, "ISA 서민형 세금": max(g - 400, 0) * .099,
                  "일반계좌 세금(15.4%)": g * .154}
        out[k]["일반형 절세액"] = out[k]["일반계좌 세금(15.4%)"] - out[k]["ISA 일반형 세금"]
        out[k]["서민형 절세액"] = out[k]["일반계좌 세금(15.4%)"] - out[k]["ISA 서민형 세금"]
    show(f"3. 세금 비교 {H//12}년 (중간 경우, 매도 시점 한 번 과세 가정)", out)

# ---------- 4. 도중 손실과 회복 ----------
for H in [36, 120]:
    R = boot(H)
    out = {k: stats(*paths(R, w)) for k, w in mixes.items()}
    show(f"4. 도중 손실 경험 {H//12}년 (가상)", {k: {c: v[c] for c in ["도중 -10% 이상 볼 확률%", "도중 -20% 이상 볼 확률%",
                                                                   "원금 아래 최장(중간, 개월)", "원금 아래 최장(하위10%, 개월)"]} for k, v in out.items()}, 1)

# ---------- 5. 마지막 1년에 위험 줄이기 (3년 뒤 돈을 쓸 때) ----------
def paths_glide(R, w0, w1, last):
    """마지막 last 개월 동안 비중을 w0 에서 w1 으로 바꾼다. 기존 잔액도 그 비중으로 옮긴다고 본다."""
    H_ = R.shape[1]
    rp = np.where(np.arange(H_)[None, :] < H_ - last, R @ np.asarray(w0, float), R @ np.asarray(w1, float))
    v = np.zeros(len(R)); V = np.zeros(rp.shape)
    for t in range(H_):
        v = (v + M) * (1 + rp[:, t]); V[:, t] = v
    return V, M * np.arange(1, H_ + 1)


for label, R in [("가상", boot(36)), ("역사", hist(36))]:
    base_w = W(.5, .5)
    out = {"계속 나스닥50/SCHD50": stats(*paths(R, base_w))}
    for last in [6, 12]:
        out[f"마지막 {last}개월 나스닥25/SCHD25/CD50"] = stats(*paths_glide(R, base_w, W(.25, .25, 0, 0, 0, .5), last))
        out[f"마지막 {last}개월 전부 CD"] = stats(*paths_glide(R, base_w, W(cash=1), last))
    out["계속 나스닥50/SCHD25/금25"] = stats(*paths(R, W(.5, .25, .25)))
    show(f"5. 3년 뒤 쓸 돈일 때 마지막에 위험 줄이기 / {label}",
         {k: {c: v[c] for c in ["중간", "하위10%", "상위10%", "원금미달%"]} for k, v in out.items()})
