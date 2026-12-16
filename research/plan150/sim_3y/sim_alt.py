"""나스닥100 50%의 짝을 바꿔 가며 3년 적립 결과를 비교한다 (SCHD 대신 무엇을 섞을까).

짝 후보(괄호는 계산에 쓴 미국 ETF, 원화 환산): 배당다우존스(DVY), S&P500(SPY), S&P500 동일가중(RSP),
금(GLD), 미국채10년(IEF), 미국 종합채권(AGG), 헬스케어(XLV), 필수소비재(XLP), 선진국(EFA), 코스피(지수/EWY).
공통 표본은 금 ETF가 시작한 2004-12 이후.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).parent))
import sim  # noqa: E402

T = {"S&P500": "SPY", "S&P500동일가중": "RSP", "금": "GLD", "미국채10년": "IEF", "미국종합채권": "AGG",
     "헬스케어": "XLV", "필수소비재": "XLP", "선진국(미국 제외)": "EFA"}
SCHD_ADJ = 0.019  # SCHD가 DVY보다 연 1.9%p 높았던 차이 (2012~2026)


def load():
    """원화 월 수익률 표 (2004-12~). 열: NDX, 배당다우존스(DVY), 코스피, CASH, 짝 후보들, 배당다우존스(SCHD 보정)"""
    u = pd.read_csv("data/plan150/universe_krw.csv", index_col=0, parse_dates=True).ffill()
    px = pq.read_table("data/plan150_raw/prices.parquet", columns=["date", "ticker", "adj_close"],
                       filters=[("ticker", "in", list(T.values()))]).to_pandas()
    px["date"] = pd.to_datetime(px["date"])
    w = px.pivot_table(index="date", columns="ticker", values="adj_close", aggfunc="last").sort_index()
    w = w.reindex(u.index).ffill().mul(u["달러현금(환율)"], axis=0)
    m = pd.DataFrame({k: w[v] for k, v in T.items()}).resample("ME").last().pct_change(fill_method=None)
    base = sim.r
    r = pd.concat([base[["NDX", "DIV", "KOR", "CASH"]].rename(columns={"DIV": "배당다우존스(DVY)", "KOR": "코스피"}), m], axis=1, sort=True)
    r = r.loc["2004-12":].dropna()
    r["배당다우존스(SCHD 보정)"] = r["배당다우존스(DVY)"] + SCHD_ADJ / 12
    return r


if __name__ == "__main__":
    r = load()
    cols = list(r.columns)
    print(f"표본 {r.index[0].date()} ~ {r.index[-1].date()} {len(r)}개월")
    st = pd.DataFrame({"연수익%": ((1 + r).prod() ** (12 / len(r)) - 1) * 100, "연변동성%": r.std() * np.sqrt(12) * 100,
                       "최악 12개월%": (r.add(1).rolling(12).apply(np.prod, raw=True) - 1).min() * 100,
                       "나스닥 상관": r.corr()["NDX"],
                       "나스닥 -5% 넘게 빠진 달 평균%": r[r["NDX"] < -.05].mean() * 100})
    print(st.drop(index="CASH").round(2).sort_values("나스닥 상관").to_string())

    old = sim.r
    sim.r = r
    sim.N_BOOT = 20000
    pairs = [c for c in cols if c not in ("NDX", "CASH")]
    mixes = {f"나스닥50 + {c}50": {"NDX": .5, c: .5} for c in pairs}
    mixes.update({"나스닥100 단독": {"NDX": 1.0},
                  "나스닥50 + 배당(SCHD)25 + 금25": {"NDX": .5, "배당다우존스(SCHD 보정)": .25, "금": .25},
                  "나스닥50 + S&P500 25 + 금25": {"NDX": .5, "S&P500": .25, "금": .25},
                  "나스닥40 + 배당(SCHD)30 + 금15 + 미국채15": {"NDX": .4, "배당다우존스(SCHD 보정)": .3, "금": .15, "미국채10년": .15},
                  "나스닥50 + 배당(SCHD)30 + 금20": {"NDX": .5, "배당다우존스(SCHD 보정)": .3, "금": .2}})
    res = {}
    for label, getter in {"역사": lambda: sim.hist(cols), "가상": lambda: sim.boot(cols)}.items():
        R, _, _ = getter()
        out = {}
        for name, wt in mixes.items():
            o = sim.run(R, [wt.get(c, 0) for c in cols])
            d = sim.row(o)
            out[name] = {"중간": d["중간"], "하위10%": d["하위10%"], "최악": d["최악"], "원금미달%": d["원금미달확률%"],
                         "도중최악(하위10%)%": d["도중최악(하위10%)%"]}
        df = pd.DataFrame(out).T.sort_values("하위10%", ascending=False)
        res[label] = df
        print(f"\n## 3년 적립 결과 / {label} 2004-12~ / 경로 {len(R):,}개 (하위10% 높은 순)")
        print(df.round(1).to_string())
    sim.r = old
