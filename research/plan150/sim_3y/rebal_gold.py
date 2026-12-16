"""금을 넣은 배분에서 리밸런싱 방식 비교 (나스닥50/SCHD25/금25, 나스닥50/SCHD35/금15). 3년·10년 적립."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import sim  # noqa: E402
import sim_alt  # noqa: E402

r = sim_alt.load()
cols = ["NDX", "배당다우존스(SCHD 보정)", "금"]
sim.r = r[cols]
methods = {"반반 납입만, 안 맞춤": dict(mode="fixed"), "지금 규칙 (5%p 넘으면 낮은 쪽만 매수)": dict(mode="rule5"),
           "매달 모자란 쪽부터 매수": dict(mode="fill"), "+ 1년마다 팔아 맞춤": dict(mode="fill", period=12),
           "+ 10%p 벗어나면 팔아 맞춤": dict(mode="fill", band=.10)}
for H in [36, 120]:
    sim.H, sim.N_BOOT = H, 20000
    R, _, _ = sim.boot(cols)
    for wname, w in {"나스닥50/SCHD25/금25": [.5, .25, .25], "나스닥50/SCHD35/금15": [.5, .35, .15]}.items():
        out = {}
        for k, kw in methods.items():
            o = sim.run(R, w, **kw); d = sim.row(o)
            out[k] = {"중간": d["중간"], "하위10%": d["하위10%"], "원금미달%": d["원금미달확률%"],
                      "평균 어긋남%p": o["dev"].mean() * 100, "매도 횟수": o["sells"].mean()}
        print(f"\n## {H//12}년 / {wname} / 가상 2004-12~")
        print(pd.DataFrame(out).T.round(1).to_string())
