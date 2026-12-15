"""SCHD 연도별 총수익률(웹 자료)과 시뮬레이션에 대신 쓴 DVY를 비교한다.

SCHD 시세는 이 환경에서 받을 수 없어 연도별 총수익률(배당 재투자, 달러)을 손으로 옮겨 적었다.
출처: investmentvisual.com, totalrealreturns.com (2012~2025), 2026은 12/11까지 연초 대비.
"""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

SCHD = {2012: .1139, 2013: .3288, 2014: .1169, 2015: -.0030, 2016: .1645, 2017: .2085, 2018: -.0556,
        2019: .2729, 2020: .1503, 2021: .2987, 2022: -.0326, 2023: .0454, 2024: .1166, 2025: .0434, 2026: .2808}

if __name__ == "__main__":
    px = pq.read_table("data/plan150_raw/prices.parquet", columns=["date", "ticker", "adj_close"],
                       filters=[("ticker", "in", ["DVY", "QQQ", "SPY", "IWD"])]).to_pandas()
    px["date"] = pd.to_datetime(px["date"])
    w = px.pivot_table(index="date", columns="ticker", values="adj_close", aggfunc="last").sort_index()
    w = w.loc[:"2026-12-11"]
    y = w.resample("YE").last().pct_change().loc["2012":]
    y.index = y.index.year
    t = y.assign(SCHD=pd.Series(SCHD))[["SCHD", "DVY", "QQQ", "SPY"]]
    t["SCHD-DVY"] = t["SCHD"] - t["DVY"]
    print((t * 100).round(1).to_string())
    full = t.loc[2012:2025]
    cagr = (1 + full).prod() ** (1 / len(full)) - 1
    print("\n2012~2025 연평균:", (cagr * 100).round(1).to_dict())
    print("2026 포함 연평균:", (((1 + t).prod() ** (1 / len(t)) - 1) * 100).round(1).to_dict())
    print("연수익 표준편차:", (full.std() * 100).round(1).to_dict())
    print("QQQ와 연수익 상관:", full.corr()["QQQ"].round(2).to_dict())
    print("SCHD-DVY 상관:", round(full["SCHD"].corr(full["DVY"]), 2))
    print("QQQ 하락 해(2015·2018·2022) 평균:", (t.loc[[2018, 2022]].mean() * 100).round(1).to_dict())
    # 반반(나스닥100+SCHD vs +DVY), 매년 리밸런싱, 달러 기준
    for k in ["SCHD", "DVY"]:
        mix = (t["QQQ"] + t[k]) / 2
        print(f"QQQ50/{k}50 연평균 {((1+mix).prod()**(1/len(mix))-1)*100:.1f}%  최악연도 {mix.min()*100:.1f}% ({mix.idxmin()})")
