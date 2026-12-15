"""3년 시뮬레이션용 월간 원화 수익률 표를 만든다.

출력: data/plan150/monthly_krw_3y.csv  (열: NDX, DIV, SOX, KOR, CASH / 2000-06 ~)
  NDX  나스닥100 (QQQ + NDX 지수 접합, 원화 환산)
  DIV  미국배당다우존스 대용. 2003-12 부터 DVY, 그 전은 러셀1000 가치주 ETF IWD 로 이어 붙임
  SOX  필라델피아반도체 SOXX (2001-08 부터, 그 전은 빈칸)
  KOR  2014-10 부터 코스피 지수, 그 전은 한국 주식 ETF EWY 를 원화로 환산해 이어 붙임
  CASH 연 3% 가정
먼저 research/plan150/fetch_data.py 를 실행해 둬야 한다.
"""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

u = pd.read_csv("data/plan150/universe_krw.csv", index_col=0, parse_dates=True).ffill()
px = pq.read_table("data/plan150_raw/prices.parquet", columns=["date", "ticker", "adj_close"],
                   filters=[("ticker", "in", ["IWD", "EWY"])]).to_pandas()
px["date"] = pd.to_datetime(px["date"])
w = px.pivot_table(index="date", columns="ticker", values="adj_close", aggfunc="last").sort_index()
w = w.reindex(u.index).ffill().mul(u["달러현금(환율)"], axis=0)

lv = pd.DataFrame({"NDX": u["나스닥100"], "DVY": u["배당다우존스"], "SOX": u["필라델피아반도체"],
                   "KOSPI": u["코스피"], "IWD": w["IWD"], "EWY": w["EWY"]}).resample("ME").last()
x = lv.pct_change(fill_method=None)
r = pd.DataFrame({"NDX": x["NDX"], "DIV": x["DVY"].fillna(x["IWD"]), "SOX": x["SOX"],
                  "KOR": x["KOSPI"].fillna(x["EWY"])})
r = r.loc[r["DIV"].first_valid_index():]
r["CASH"] = 0.03 / 12
r.to_csv("data/plan150/monthly_krw_3y.csv")

print(r.index[0].date(), "~", r.index[-1].date(), len(r), "개월")
print("DVY 시작", x["DVY"].first_valid_index().date(), "/ 코스피 지수 시작", x["KOSPI"].first_valid_index().date(),
      "/ SOX 시작", r["SOX"].first_valid_index().date())
for name, s in [("전체", r), ("2003-12 이후", r.loc["2003-12":]), ("2014-10 이후", r.loc["2014-10":])]:
    d = s.drop(columns="CASH")
    n = d.notna().sum()
    print(name)
    print(pd.DataFrame({"연수익": ((1 + d.fillna(0)).prod() ** (12 / n) - 1).round(3),
                        "연변동성": (d.std() * np.sqrt(12)).round(3)}).T.to_string())
print(r.drop(columns="CASH").corr().round(2).to_string())
lvl = (1 + r["NDX"]).cumprod()
print("나스닥100 월말 기준 12개월 고점 대비:", round(float(lvl.iloc[-1] / lvl.iloc[-13:].max() - 1), 3))
# 이어 붙인 대용 자료가 겹치는 구간에서 얼마나 비슷한지
ov = x.dropna(subset=["DVY", "IWD"]); ok = x.dropna(subset=["KOSPI", "EWY"])
print("DVY-IWD 월수익 상관", round(ov["DVY"].corr(ov["IWD"]), 2), "/ 코스피-EWY원화 월수익 상관", round(ok["KOSPI"].corr(ok["EWY"]), 2))
