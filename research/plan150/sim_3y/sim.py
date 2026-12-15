"""ISA 월 167만원 3년 적립 시뮬레이션. 배분 비율, 리밸런싱 방식, 기존 보유 처리, 폭락 매수 규칙을 비교한다.

입력: data/plan150/monthly_krw_3y.csv (prep.py 가 만든다)
방법: (1) 실제 역사에서 36개월 구간을 한 달씩 밀며 전부 계산 (2) 6개월 덩어리를 무작위로 이어 붙인 가상 경로 2만 개
금액 단위는 만원.
"""
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

H, M, N_BOOT, BLOCK, COST = 36, 167.0, 20000, 6, 0.001
r = pd.read_csv("data/plan150/monthly_krw_3y.csv", index_col=0, parse_dates=True)
pd.set_option("display.width", 200)
# 폭락 매수 규칙 판정용 나스닥100 월말 수준. 수익률 표보다 앞선 1999년부터 있어 모든 구간에 직전 12개월이 붙는다.
NDX_LVL = pd.read_csv("data/plan150/universe_krw.csv", index_col=0, parse_dates=True)["나스닥100"].ffill().resample("ME").last().dropna()


def hist(cols, start=None):
    """역사 구간 전부. 반환: 수익률 (구간수, 36, 자산수), 시작 직전 12개월 나스닥 수준 (구간수, 13), 시작월"""
    d = r.loc[start:] if start else r
    d = d[cols].dropna()
    R = sliding_window_view(d.values, H, axis=0).transpose(0, 2, 1)
    pos = NDX_LVL.index.get_indexer(d.index[:len(R)])      # 각 구간 첫 달의 위치
    pre = np.stack([NDX_LVL.values[i - 13:i] for i in pos])  # 시작 직전 월말까지 13개
    return R, pre, d.index[:len(R)]


def boot(cols, start=None, seed=7, shift=None):
    """블록 부트스트랩 경로. 시작 직전 12개월 나스닥 수준은 지금 실제 값을 쓴다."""
    d = r.loc[start:] if start else r
    d = d[cols].dropna()
    v = d.values.copy()
    if shift:
        for c, a in shift.items():
            v[:, cols.index(c)] += a / 12
    g = np.random.default_rng(seed)
    nb = H // BLOCK
    s = g.integers(0, len(v), size=(N_BOOT, nb))
    idx = (s[:, :, None] + np.arange(BLOCK)[None, None, :]).reshape(N_BOOT, H) % len(v)
    return v[idx], np.tile(NDX_LVL.values[-13:], (N_BOOT, 1)), None


def run(R, w, mode="fill", period=0, band=0.0, start=None, pre=None, crash=None, monthly=M):
    """적립 시뮬레이션.
    mode  fixed 정해진 비율대로만 납입 / rule5 지금 규칙(5%p 넘게 높은 쪽엔 납입 안 함) / fill 모자란 쪽부터 채움
    period k개월마다 팔아서 맞춤, band 목표에서 그만큼 벗어나면 팔아서 맞춤 (둘 다 0이면 팔지 않음)
    crash (기준 낙폭, 폭락 때 목표 비중) 나스닥이 12개월 고점 대비 기준 이하면 그 달 목표 비중을 바꿈
    """
    P, _, A = R.shape
    w = np.asarray(w, float)
    hold = np.tile(np.zeros(A) if start is None else np.asarray(start, float), (P, 1))
    paid = hold.sum(1).copy()
    worst = np.zeros(P); sells = np.zeros(P); cost = np.zeros(P); dev = np.zeros(P); crash_m = np.zeros(P)
    lv = None if pre is None else pre.copy()
    for t in range(H):
        wt = np.tile(w, (P, 1))
        if crash is not None:
            dd = lv[:, -1] / np.nanmax(lv, axis=1) - 1
            hit = dd <= crash[0]
            wt[hit] = np.asarray(crash[1], float)
            crash_m += hit
        tot = hold.sum(1) + monthly
        want = wt * tot[:, None]
        cur_w = np.divide(hold, hold.sum(1, keepdims=True), out=wt.copy(), where=hold.sum(1, keepdims=True) > 0)
        gap = np.abs(cur_w - wt).max(1)
        dev += gap
        do_sell = np.zeros(P, bool)
        if period and t > 0 and t % period == 0:
            do_sell[:] = True
        if band:
            do_sell |= gap > band
        if mode == "fixed":
            add = wt * monthly
        elif mode == "rule5":
            ok = (cur_w - wt) <= 0.05
            share = wt * ok
            share = np.where(share.sum(1, keepdims=True) > 0, share, wt)
            add = share / share.sum(1, keepdims=True) * monthly
        else:
            short = np.clip(want - hold, 0, None)
            ss = short.sum(1, keepdims=True)
            add = np.where(ss > 0, short / np.where(ss > 0, ss, 1) * monthly, wt * monthly)
        new = hold + add
        sold = np.clip(hold - want, 0, None).sum(1)      # 목표로 맞추려면 팔아야 하는 금액
        do_sell &= sold > 1e-9
        c = np.where(do_sell, 2 * sold * COST, 0.0)
        new = np.where(do_sell[:, None], want * (1 - c / tot)[:, None], new)
        sells += do_sell; cost += c
        paid += monthly
        hold = new * (1 + R[:, t, :])
        worst = np.minimum(worst, hold.sum(1) / paid - 1)
        if lv is not None:
            lv = np.concatenate([lv[:, 1:], (lv[:, -1] * (1 + R[:, t, 0]))[:, None]], axis=1)
    return dict(final=hold.sum(1), paid=paid, worst=worst, sells=sells, cost=cost, dev=dev / H, crash_m=crash_m)


def row(o):
    f, p = o["final"], o["paid"][0]
    return {"중간": np.median(f), "하위10%": np.percentile(f, 10), "상위10%": np.percentile(f, 90), "최악": f.min(),
            "원금미달확률%": (f < p).mean() * 100, "도중최악(중간)%": np.median(o["worst"]) * 100,
            "도중최악(하위10%)%": np.percentile(o["worst"], 10) * 100}


def show(title, rows, dec=0):
    print("\n## " + title)
    print(pd.DataFrame(rows).T.round(dec).to_string())


AB = ["NDX", "DIV"]
C4 = ["NDX", "DIV", "SOX", "KOR", "CASH"]

if __name__ == "__main__":
    print(f"표본 {r.index[0].date()} ~ {r.index[-1].date()} {len(r)}개월 / 월 {M:.0f}만원 × {H}개월 = 원금 {M*H:,.0f}만원")

    # ---------- A. 배분 비율 ----------
    grid = [0, .2, .3, .4, .5, .6, .7, .8, 1.0]
    samples = {
        "역사 2000-06~ (닷컴 붕괴 포함)": hist(AB),
        "역사 2003-12~ (DVY 실제 구간)": hist(AB, "2003-12"),
        "가상 2000-06~ 표본": boot(AB),
        "가상 2003-12~ 표본": boot(AB, "2003-12"),
        "가상 2000-06~, 배당 +2%p (SCHD 가정)": boot(AB, shift={"DIV": .02}),
        "가상 2003-12~, 나스닥 -5%p (과거보다 부진 가정)": boot(AB, "2003-12", shift={"NDX": -.05}),
    }
    for name, (R, pre, _) in samples.items():
        show(f"A. 나스닥 비중별 3년 결과 / {name} / 경로 {len(R):,}개",
             {f"나스닥 {int(w*100)}": row(run(R, [w, 1 - w])) for w in grid})

    # 현금을 섞는 안, 예전 네 종목 안
    C4 = ["NDX", "DIV", "SOX", "KOR", "CASH"]
    alts = {"나스닥50/배당50": [.5, .5, 0, 0, 0], "나스닥45/배당45/현금10": [.45, .45, 0, 0, .1],
            "나스닥40/배당40/현금20": [.4, .4, 0, 0, .2], "나스닥35/배당50/현금15 (금리 신호 때 배분)": [.35, .5, 0, 0, .15],
            "예전 공격형 나스닥50/코스피25/반도체15/현금10": [.5, 0, .15, .25, .1]}
    for name, (R, pre, _) in {"역사 2001-08~": hist(C4), "가상 2001-08~ 표본": boot(C4)}.items():
        show(f"A2. 현금 섞기와 예전 배분 / {name} / 경로 {len(R):,}개", {k: row(run(R, v)) for k, v in alts.items()})

    # ---------- B. 리밸런싱 방식 (50/50) ----------
    methods = {
        "반반 납입만, 안 맞춤": dict(mode="fixed"),
        "지금 규칙 (5%p 넘으면 낮은 쪽만 매수)": dict(mode="rule5"),
        "매달 모자란 쪽부터 매수": dict(mode="fill"),
        "모자란 쪽 매수 + 1년마다 팔아 맞춤": dict(mode="fill", period=12),
        "모자란 쪽 매수 + 분기마다 팔아 맞춤": dict(mode="fill", period=3),
        "모자란 쪽 매수 + 매달 팔아 맞춤": dict(mode="fill", period=1),
        "모자란 쪽 매수 + 5%p 벗어나면 팔아 맞춤": dict(mode="fill", band=.05),
        "모자란 쪽 매수 + 10%p 벗어나면 팔아 맞춤": dict(mode="fill", band=.10),
    }
    for sname, st in [("0원에서 시작", None), ("이미 5,000만원(반반) 있는 상태에서 시작", [2500, 2500])]:
        for name, (R, pre, _) in {"역사 2000-06~": hist(AB), "가상 2000-06~ 표본": boot(AB)}.items():
            out = {}
            for k, kw in methods.items():
                o = run(R, [.5, .5], start=st, **kw)
                d = row(o)
                out[k] = {"중간": d["중간"], "하위10%": d["하위10%"], "원금미달확률%": d["원금미달확률%"],
                          "도중최악(하위10%)%": d["도중최악(하위10%)%"], "평균 어긋남%p": o["dev"].mean() * 100,
                          "매도 횟수": o["sells"].mean(), "거래비용": o["cost"].mean()}
            show(f"B. 리밸런싱 방식 / {sname} / {name}", out, 1)

    # ---------- C. 기존 보유 100만원을 3년 둘 때 ----------
    for name, (R, pre, _) in {"역사 2001-08~": hist(C4), "역사 2014-10~ (코스피 실제 지수)": hist(C4, "2014-10"),
                              "가상 2001-08~ 표본": boot(C4)}.items():
        g = np.cumprod(1 + R, axis=1)[:, -1, :] * 100
        mix = np.prod(1 + R[:, :, :2].mean(2), axis=1) * 100 * (1 - 2 * COST)   # 팔고 반반으로 갈아탐, 매달 맞춤
        out = {}
        for k, v in {"코스피 (TIGER 200)": g[:, 3], "반도체": g[:, 2], "CD금리": g[:, 4], "팔아서 나스닥50/배당50": mix}.items():
            out[k] = {"중간": np.median(v), "하위10%": np.percentile(v, 10), "상위10%": np.percentile(v, 90), "최악": v.min(),
                      "원금미달확률%": (v < 100).mean() * 100, "반반 섞기가 이길 확률%": (mix > v).mean() * 100}
        show(f"C. 100만원을 3년 그대로 둘 때 / {name} / 경로 {len(R):,}개", out, 1)

    # ---------- E. 기존 보유를 옮긴다면 한 번에, 아니면 나눠서 ----------
    def staged(R, src, k):
        """100만원을 k개월에 나눠 src 자산에서 나스닥50/배당50으로 옮길 때 36개월 뒤 금액"""
        mix = 1 + R[:, :, :2].mean(2); s_ = 1 + R[:, :, src]
        out = np.zeros(len(R))
        for j in range(k):
            out += 100 / k * (1 - 2 * COST) * np.prod(s_[:, :j], axis=1) * np.prod(mix[:, j:], axis=1)
        return out


    for name, (R, pre, _) in {"역사 2001-08~": hist(C4), "가상 2001-08~ 표본": boot(C4)}.items():
        out = {}
        for sname, src in [("CD금리", 4), ("코스피", 3), ("반도체", 2)]:
            base = staged(R, src, 1)
            for k in [1, 6, 12]:
                v = staged(R, src, k)
                out[f"{sname}에서 {'한 번에' if k == 1 else f'{k}개월에 나눠'}"] = {
                    "중간": np.median(v), "하위10%": np.percentile(v, 10), "최악": v.min(),
                    "원금미달확률%": (v < 100).mean() * 100, "한 번에 옮긴 쪽이 이길 확률%": (base > v).mean() * 100 if k > 1 else np.nan}
        show(f"E. 100만원을 섞기로 옮기는 속도 / {name}", out, 1)

    # ---------- D. 폭락 매수 규칙과 지금 같은 출발점 ----------
    for name, (R, pre, _) in {"역사 2000-06~": hist(AB),
                              "가상 2000-06~ 표본 (지금 낙폭 -26%에서 출발)": boot(AB)}.items():
        out = {}
        for k, kw in {"반반 고정": {}, "-30% 이하면 나스닥60/배당40 (지금 규칙)": dict(crash=(-.30, [.6, .4])),
                      "-30% 이하면 나스닥70/배당30": dict(crash=(-.30, [.7, .3])),
                      "-20% 이하면 나스닥60/배당40": dict(crash=(-.20, [.6, .4])),
                      "-20% 이하면 나스닥70/배당30": dict(crash=(-.20, [.7, .3]))}.items():
            o = run(R, [.5, .5], pre=pre, **kw)
            d = row(o)
            out[k] = {"중간": d["중간"], "하위10%": d["하위10%"], "최악": d["최악"], "원금미달확률%": d["원금미달확률%"],
                      "도중최악(하위10%)%": d["도중최악(하위10%)%"], "발동 개월(평균)": o["crash_m"].mean()}
        show(f"D. 폭락 매수 규칙 / {name} / 경로 {len(R):,}개", out, 1)

    # 지금처럼 나스닥이 고점 대비 -20% 이하일 때 시작한 실제 구간
    R, pre, idx = hist(AB)
    dd = pre[:, -1] / np.nanmax(pre, axis=1) - 1
    sel = dd <= -.20
    print(f"\n## D2. 나스닥이 12개월 고점 대비 -20% 이하일 때 시작한 실제 36개월 구간 {sel.sum()}개 (전체 {len(R)}개 중)")
    res = pd.DataFrame({f"나스닥 {int(w*100)}": run(R[sel], [w, 1 - w])["final"] for w in [0, .3, .5, .7, 1.0]}, index=idx[sel].strftime("%Y-%m"))
    res.insert(0, "시작 낙폭%", (dd[sel] * 100).round(0))
    yr = res.groupby(res.index.str[:4]).agg(["min", "median", "max"]).round(0)
    print(yr.to_string())
    print("원금 미달 구간 수:", {c: int((res[c] < M * H).sum()) for c in res.columns[1:]})
