import pandas as pd, numpy as np
r=pd.read_csv("data/plan150/monthly_krw_qqq_dvy.csv",index_col=0,parse_dates=True)
R=r[["QQQ","DVY","CASH"]].values; N=len(R); L=96
rng=np.random.default_rng(21)
def boot(L,B=6):
    idx=[]
    while len(idx)<L:
        s=rng.integers(0,N-B); idx.extend(range(s,s+B))
    return R[idx[:L]]
paths=[boot(L) for _ in range(20000)]
def path_vals(p,w,isa_m,sav_m,gen_m=0):
    w=np.array(w,float); isa=np.zeros(3); gen=np.zeros(3); sav=0.0; v=[]
    for t in range(L):
        isa+=w*isa_m; gen+=w*gen_m; sav+=sav_m
        isa*=1+p[t]; gen*=1+p[t]; sav*=1+0.032/12
        v.append(isa.sum()+gen.sum()+sav)
    return np.array(v)
def first(v,T):
    i=np.argmax(v>=T); return i+1 if v[i]>=T else np.nan
cfg={"실제: ISA167(나스닥50/배당50)+적금133":([.5,.5,0],167,133,0),
     "ISA167(나스닥50/배당50)+일반계좌133 같은 비율":([.5,.5,0],167,0,133),
     "ISA167(나스닥100)+적금133":([1,0,0],167,133,0),
     "전부 적금 300(3.2%)":([0,0,1],0,300,0)}
rows={}
for nm,(w,a,b,c) in cfg.items():
    m1=[];m2=[];e3=[];e5=[]
    for p in paths:
        v=path_vals(p,w,a,b,c); m1.append(first(v,10000)); m2.append(first(v,20000)); e3.append(v[35]); e5.append(v[59])
    m1=np.array(m1);m2=np.array(m2)
    rows[nm]={"1억 중간":f"{np.nanmedian(m1):.0f}개월","1억 빠른10%~늦은10%":f"{np.nanpercentile(m1,10):.0f}~{np.nanpercentile(m1,90):.0f}개월",
              "2억 중간":f"{np.nanmedian(m2):.0f}개월","2억 빠른10%~늦은10%":f"{np.nanpercentile(m2,10):.0f}~{np.nanpercentile(m2,90):.0f}개월",
              "3년 뒤 중간":f"{np.median(e3)/1e4:.2f}억","5년 뒤 중간":f"{np.median(e5)/1e4:.2f}억","5년 뒤 하위10%":f"{np.percentile(e5,10)/1e4:.2f}억"}
print("== H) 실제 구조 기준, 1억·2억 도달 시점 (세전, 몬테카를로 2만 경로, 2026년 12월 0원에서 출발 가정)")
print(pd.DataFrame(rows).T.to_string())
