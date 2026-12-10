import pandas as pd, numpy as np
r=pd.read_csv("data/plan150/monthly_krw_qqq_dvy.csv",index_col=0,parse_dates=True)
R=r[["QQQ","DVY","CASH"]].values; N=len(R); H=24; T=10000
rng=np.random.default_rng(7)
def boot(L,B=6,src=R):
    n=len(src); idx=[]
    while len(idx)<L:
        s=rng.integers(0,n-B); idx.extend(range(s,s+B))
    return src[idx[:L]]
def run(path,w,mon,start=0.0):
    w=np.array(w,float); h=w*start if start else np.zeros(3); vals=[]; mn=0
    for t in range(len(path)):
        tot=h.sum()+mon; need=np.maximum(tot*w-h,0)
        h+= need/need.sum()*mon if need.sum()>0 else w*mon
        h*=1+path[t]; vals.append(h.sum())
    return np.array(vals)
paths=[boot(H) for _ in range(10000)]
mixes={"나스닥100":[1,0,0],"나스닥60/배당40":[.6,.4,0],"나스닥50/배당50":[.5,.5,0],"배당100":[0,1,0]}

print("== A) 월 납입액을 늘리면 (몬테카를로 1만 경로, 24개월에 1억 확률 / 중간값)")
rows={}
for mon in [300,350,400,420,450]:
    rows[f"월 {mon}만"]={k:f"{(np.array([run(p,w,mon)[-1] for p in paths])>=T).mean()*100:.0f}% / {np.median([run(p,w,mon)[-1] for p in paths])/1e4:.2f}억" for k,w in mixes.items()}
print(pd.DataFrame(rows).T.to_string())

print("\n== B) 지금 이미 모은 돈이 있으면 (월 300만, 24개월에 1억 확률 / 중간값)")
rows={}
for st in [0,500,1000,2000]:
    rows[f"시작 {st}만"]={k:f"{(np.array([run(p,w,300,st)[-1] for p in paths])>=T).mean()*100:.0f}% / {np.median([run(p,w,300,st)[-1] for p in paths])/1e4:.2f}억" for k,w in mixes.items()}
print(pd.DataFrame(rows).T.to_string())

print("\n== C) 위험: 24개월 동안 (월 300만, 몬테카를로)")
rows={}
for k,w in mixes.items():
    ends=[];mdd=[]
    for p in paths:
        v=run(p,w,300); inv=300*np.arange(1,H+1); g=v/inv-1; ends.append(g[-1]); mdd.append(g.min())
    ends=np.array(ends); mdd=np.array(mdd)
    rows[k]={"24개월 뒤 원금 손실 확률":f"{(ends<0).mean()*100:.0f}%","수익률 중간값":f"{np.median(ends)*100:+.1f}%","중간에 겪는 최악 평가손익(중간값)":f"{np.median(mdd)*100:.1f}%","최악 평가손익 하위10%":f"{np.percentile(mdd,10)*100:.1f}%"}
print(pd.DataFrame(rows).T.to_string())

print("\n== D) 가정 바꿔 보기 (월 300만, 24개월에 1억 확률 / 중간값)")
rows={}
# D1 최근 10년만 표본
recent=R[-120:]; p_rec=[boot(H,6,recent) for _ in range(10000)]
rows["최근 10년 표본만"]={k:f"{(np.array([run(p,w,300)[-1] for p in p_rec])>=T).mean()*100:.0f}% / {np.median([run(p,w,300)[-1] for p in p_rec])/1e4:.2f}억" for k,w in mixes.items()}
# D2 SCHD가 DVY보다 연 2%p 좋았다고 가정
R2=R.copy(); R2[:,1]+=0.02/12; p2=[boot(H,6,R2) for _ in range(10000)]
rows["배당 대용 +2%p 보정(SCHD 근사)"]={k:f"{(np.array([run(p,w,300)[-1] for p in p2])>=T).mean()*100:.0f}% / {np.median([run(p,w,300)[-1] for p in p2])/1e4:.2f}억" for k,w in mixes.items()}
# D3 12개월 블록
p3=[boot(H,12) for _ in range(10000)]
rows["12개월 블록"]={k:f"{(np.array([run(p,w,300)[-1] for p in p3])>=T).mean()*100:.0f}% / {np.median([run(p,w,300)[-1] for p in p3])/1e4:.2f}억" for k,w in mixes.items()}
print(pd.DataFrame(rows).T.to_string())

# E) 24개월에 1억을 50%/80% 확률로 만들려면 필요한 월 납입액
print("\n== E) 24개월에 1억을 확률 50%·80%로 만들려면 필요한 월 납입액")
for k,w in mixes.items():
    res={}
    for q in [50,80]:
        lo,hi=200,600
        for _ in range(14):
            mid=(lo+hi)/2; pr=(np.array([run(p,w,mid)[-1] for p in paths[:3000]])>=T).mean()*100
            lo,hi=(mid,hi) if pr<q else (lo,mid)
        res[q]=hi
    print(f"{k}: 50% → 월 {res[50]:.0f}만, 80% → 월 {res[80]:.0f}만")
