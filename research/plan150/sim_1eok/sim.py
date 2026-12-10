import pandas as pd, numpy as np
r=pd.read_csv("data/plan150/monthly_krw_qqq_dvy.csv",index_col=0,parse_dates=True)
R=r[["QQQ","DVY","CASH"]].values  # monthly returns
N=len(R); MON=300; TARGET=10000; H=24
SAV=np.array([0,0,0.032/12])  # 적금 세후 약 3.2%

def run(path, w, extra_sav=0.0, dip=None):
    # path: (H,3) returns. w: target weights over [QQQ,DVY,CASH] for invested part.
    # contribution to underweight assets (no selling). extra_sav: monthly amount to savings at 3.2%
    h=np.zeros(3); s=0.0; peak=1.0; lvl=1.0; vals=[]
    for t in range(len(path)):
        amt=MON-extra_sav
        tot=h.sum()+amt; need=np.maximum(tot*w-h,0)
        add = need/need.sum()*amt if need.sum()>0 else w*amt
        h+=add; s+=extra_sav
        if dip is not None:
            if lvl/peak-1<=dip and h[2]>0: h[0]+=h[2]; h[2]=0   # 폭락 시 현금 전부 나스닥으로
        h*=1+path[t]; s*=1+SAV[2]
        lvl*=1+path[t,0]; peak=max(peak,lvl)
        vals.append(h.sum()+s)
    return np.array(vals)

S={"나스닥100":([1,0,0],0,None),"나스닥80/배당20":([.8,.2,0],0,None),"나스닥60/배당40":([.6,.4,0],0,None),
   "나스닥50/배당50":([.5,.5,0],0,None),"나스닥40/배당60":([.4,.6,0],0,None),"배당100":([0,1,0],0,None),
   "나스닥40/배당40/현금20(폭락시 투입)":([.4,.4,.2],0,-0.25),
   "적금100(3.2%)":([0,0,1],300,None),
   "실제구조: ISA167(나스닥50/배당50)+적금133":([.5,.5,0],133,None)}
S["실제구조: ISA167(나스닥50/배당50)+적금133"]=([.5,.5,0],133,None)

def summ(ends, months_to):
    e=np.array(ends); m=np.array(months_to,dtype=float)
    return [f"{(e>=TARGET).mean()*100:.0f}%", f"{np.median(e)/1e4:.2f}억", f"{np.percentile(e,10)/1e4:.2f}억", f"{e.min()/1e4:.2f}억", f"{np.nanmedian(m):.0f}개월", f"{np.nanpercentile(m,90):.0f}개월"]

def months_to_target(path,w,sav,dip):
    v=run(path,w,sav,dip); idx=np.argmax(v>=TARGET)
    return idx+1 if v[idx]>=TARGET else np.nan

out={}
# 1) 역사 롤링 (24개월 끝값) + 1억 도달 개월수(최대 60개월)
for name,(w,sav,dip) in S.items():
    w=np.array(w,float); ends=[];mt=[]
    for st in range(0,N-H+1):
        ends.append(run(R[st:st+H],w,sav,dip)[-1])
    for st in range(0,N-60+1):
        mt.append(months_to_target(R[st:st+60],w,sav,dip))
    out[name]=summ(ends,mt)
cols=["24개월에 1억 확률","중간값","하위10%","최악","1억까지 중간","1억까지 하위10%"]
print("== 1) 역사 구간 (2004~2026, 24개월 창",N-H+1,"개)")
print(pd.DataFrame(out,index=cols).T.to_string())

# 2) 블록 부트스트랩
rng=np.random.default_rng(42); P=20000; B=6
def boot(L):
    idx=[]
    while len(idx)<L:
        s=rng.integers(0,N-B); idx.extend(range(s,s+B))
    return R[idx[:L]]
paths=[boot(60) for _ in range(P)]
out2={}
for name,(w,sav,dip) in S.items():
    w=np.array(w,float); ends=[];mt=[]
    for p in paths:
        v=run(p,w,sav,dip); ends.append(v[H-1]); i=np.argmax(v>=TARGET); mt.append(i+1 if v[i]>=TARGET else np.nan)
    out2[name]=summ(ends,mt)
print("\n== 2) 몬테카를로 (블록 부트스트랩",P,"경로, 6개월 블록)")
print(pd.DataFrame(out2,index=cols).T.to_string())

# 3) 지금과 비슷한 출발: 나스닥100(원화) 고점 대비 -20% 이하에서 시작한 구간만
lvl=np.cumprod(1+R[:,0]); dd=lvl/np.maximum.accumulate(lvl)-1
starts=[i for i in range(N-H+1) if dd[i-1 if i>0 else 0]<=-0.20]
out3={}
for name,(w,sav,dip) in S.items():
    w=np.array(w,float); ends=[run(R[st:st+H],w,sav,dip)[-1] for st in starts]
    e=np.array(ends); out3[name]=[f"{(e>=TARGET).mean()*100:.0f}%",f"{np.median(e)/1e4:.2f}억",f"{np.percentile(e,10)/1e4:.2f}억",f"{e.min()/1e4:.2f}억"]
print("\n== 3) 지금처럼 나스닥 고점 대비 -20% 이하에서 출발한 구간만 (",len(starts),"개 )")
print(pd.DataFrame(out3,index=cols[:4]).T.to_string())

# 결정론적: 24개월에 1억 되려면 필요한 연수익률
from math import isclose
lo,hi=0,0.2
for _ in range(100):
    mid=(lo+hi)/2; fv=sum(MON*(1+mid)**(H-k) for k in range(H))
    lo,hi=(mid,hi) if fv<TARGET else (lo,mid)
print(f"\n원금 {MON*H/1e4:.2f}억. 24개월에 1억이 되려면 필요한 월수익 {lo*100:.2f}% = 연 {((1+lo)**12-1)*100:.0f}%")
for a in [0,0.07,0.15]:
    mm=a/12 if a else 0; v=0;k=0
    while v<TARGET: v=v*(1+((1+a)**(1/12)-1))+MON; k+=1
    print(f"연 {a*100:.0f}% 고정이면 1억까지 {k}개월")
