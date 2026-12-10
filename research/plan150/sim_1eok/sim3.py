import pandas as pd, numpy as np
r=pd.read_csv("data/plan150/monthly_krw_qqq_dvy.csv",index_col=0,parse_dates=True)
R=r[["QQQ","DVY","CASH"]].values; N=len(R); H=24; T=10000
rng=np.random.default_rng(11)
def boot(L,B=6):
    idx=[]
    while len(idx)<L:
        s=rng.integers(0,N-B); idx.extend(range(s,s+B))
    return R[idx[:L]]
paths=[boot(H) for _ in range(10000)]
hist=[R[s:s+H] for s in range(N-H+1)]

def strat(path,kind):
    h=np.zeros(3); lv=np.ones(2); pk=np.ones(2); mon=300
    for t in range(H):
        dd=lv/pk-1
        if kind=="고정 50/50":
            add=np.array([.5,.5,0])*mon
        elif kind=="모자란 쪽 채우기 50/50":
            w=np.array([.5,.5,0]); tot=h.sum()+mon; need=np.maximum(tot*w-h,0); add=need/need.sum()*mon if need.sum()>0 else w*mon
        elif kind=="더 빠진 쪽에 몰아넣기":
            add=np.array([mon,0,0]) if dd[0]<dd[1] else np.array([0,mon,0])
        elif kind=="나스닥 -20%면 나스닥 100%":
            add=np.array([mon,0,0]) if dd[0]<=-0.2 else np.array([.5,.5,0])*mon
        elif kind=="현금 20% 쌓다 -30%에 투입":
            add=np.array([.4,.4,.2])*mon
            if dd[0]<=-0.3 and h[2]>0: h[0]+=h[2]; h[2]=0
        h+=add; h*=1+path[t]; lv*=1+path[t,:2]; pk=np.maximum(pk,lv)
    return h.sum()
kinds=["고정 50/50","모자란 쪽 채우기 50/50","더 빠진 쪽에 몰아넣기","나스닥 -20%면 나스닥 100%","현금 20% 쌓다 -30%에 투입"]
rows={}
for k in kinds:
    e=np.array([strat(p,k) for p in paths]); eh=np.array([strat(p,k) for p in hist])
    rows[k]={"몬테카를로 1억 확률":f"{(e>=T).mean()*100:.0f}%","중간값":f"{np.median(e)/1e4:.2f}억","하위10%":f"{np.percentile(e,10)/1e4:.2f}억","역사구간 중간값":f"{np.median(eh)/1e4:.2f}억","역사구간 최악":f"{eh.min()/1e4:.2f}억"}
print("== F) 사는 방식 비교 (월 300만, 나스닥·배당 반반 기준)")
print(pd.DataFrame(rows).T.to_string())

# G) 현실 버전: ISA 연 2,000만 한도 + 나머지 / 세금 반영(24개월 뒤 해지 가정)
def realistic(path,w,rest):
    w=np.array(w,float); isa=np.zeros(3); gen=np.zeros(3); sav=0.0; isa_in=0; gen_in=0
    for t in range(H):
        a=167; isa+= w*a; isa_in+=a
        b=133
        if rest=="적금": sav+=b
        else: gen+=w*b; gen_in+=b
        isa*=1+path[t]; gen*=1+path[t]; sav*=1+0.032/12
    # ISA: 일반형 비과세 200만, 초과 9.9%
    gi=isa.sum()-isa_in; tax_i=max(gi-200,0)*0.099
    gg=gen.sum()-gen_in; tax_g=max(gg,0)*0.154
    return isa.sum()-tax_i + gen.sum()-tax_g + sav
rows={}
for nm,w in {"나스닥100":[1,0,0],"나스닥50/배당50":[.5,.5,0],"배당100":[0,1,0]}.items():
    for rest in ["적금","일반계좌 같은 비율"]:
        e=np.array([realistic(p,w,rest) for p in paths])
        rows[f"ISA167({nm})+나머지133 {rest}"]={"1억 확률(세후)":f"{(e>=T).mean()*100:.0f}%","중간값(세후)":f"{np.median(e)/1e4:.2f}억","하위10%":f"{np.percentile(e,10)/1e4:.2f}억"}
print("\n== G) 현실 버전: ISA 한도·세금 반영, 24개월 뒤 세후 (몬테카를로)")
print(pd.DataFrame(rows).T.to_string())
