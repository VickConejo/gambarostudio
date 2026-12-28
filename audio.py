#!/usr/bin/env python3
# Sound design procedural: ambient pad + whooshes + impacts + final accent (48k stereo)
import numpy as np, math
SR=48000; DUR=43.0; N=int(SR*DUR)
t=np.arange(N)/SR
L=np.zeros(N); R=np.zeros(N)
def env_ar(n,a,r):  # attack-release
    e=np.ones(n); ai=max(1,int(a*SR)); ri=max(1,int(r*SR))
    e[:ai]=np.linspace(0,1,ai)**2; e[-ri:]*=np.linspace(1,0,ri)
    return e
def add(sig,st,g=1.0,pan=0.0):
    s=int(st*SR); n=min(len(sig),N-s)
    if n<=0: return
    L[s:s+n]+=sig[:n]*g*(1-max(0,pan)); R[s:s+n]+=sig[:n]*g*(1+max(0,-pan))
rng=np.random.default_rng(7)
# --- ambient pad: soft detuned sines A-minor-ish, slow swell ---
for f0,lv in [(110,.16),(164.8,.10),(220,.09),(329.6,.05),(440,.04)]:
    vib=1+0.003*np.sin(2*np.pi*0.7*t+f0)
    sig=np.sin(2*np.pi*np.cumsum(f0*vib)/SR)*lv
    sig*= (0.5+0.5*np.sin(2*np.pi*0.11*t+f0*0.1))**2 * env_ar(N,4,6)
    add(sig,0,0.9,0.1)
# airy texture filtered noise
nz=rng.standard_normal(N); k=np.ones(400)/400; nzf=np.convolve(nz,k,'same')*0.028
sw=(np.clip(t/6,0,1)*(t<6))+ (0.25+0.35*np.sin(2*np.pi*0.09*t)**2)*(t>=6)
sw*= (1-np.clip((t-40)/3,0,1))
add(nzf*sw,0,1.0,-0.15)
# riser into final logo reveal (34s)
tr=t[t>=30]; tr=tr-tr[0]
nsig=len(tr); rise=(tr/4.0)**2
sc=np.sin(2*np.pi*(300*(tr)+900*(tr**2.5)/2.5))*0.10*rise
add(sc*rng.standard_normal(nsig)*3*0.4+sc, 30, 1.0, 0)
# --- whooshes at scene transitions ---
def whoosh(st,dur=0.7,f=900,g=0.5,pan=0.0):
    n=int(dur*SR); tt=np.linspace(0,dur,n)
    w=np.sin(2*np.pi*f*(tt/dur)**2/2* dur)
    body=rng.standard_normal(n)*np.hanning(n)
    sig=(w*0.5+body)*np.hanning(n)*g
    add(sig,st,1.0,pan)
for st,p in [(5.0,.2),(12.0,-.2),(25.0,.15),(34.0,0)]: whoosh(st,0.8,1200,0.55,p)
# --- soft digital ticks per service card (scene 3) ---
def tick(st,f=1400,g=0.12,pan=0.2):
    n=int(0.09*SR); tt=np.arange(n)/SR
    sig=np.sin(2*np.pi*f*tt)*np.exp(-tt*45)*g
    add(sig,st,1.0,pan)
for i,st in enumerate([13.2,16.2,19.2,22.2]): tick(st,1200+i*180,0.14,(i%2-.5)*.6)
# --- delicate impacts on kinetic type ---
def impact(st,f=70,g=.5,d=.5):
    n=int(d*SR); tt=np.arange(n)/SR
    sig=(np.sin(2*np.pi*f*tt*np.exp(-tt*3))*np.exp(-tt*7))*g
    add(sig,st,1.0,0)
for st,f,g in [(0.6,60,.5),(5.2,80,.35),(12.2,80,.35),(25.2,70,.4),(28,110,.25),(31,110,.25)]: impact(st,f,g)
# --- memorable final accent (logo reveal ~35.0s) ---
def accent(st):
    n=int(2.6*SR); tt=np.arange(n)/SR
    s=np.zeros(n)
    for f,a,d in [(660,0.5,1.6),(880,0.35,1.4),(1320,0.25,1.1),(220,0.6,0.8)]:
        s+=np.sin(2*np.pi*f*tt)*np.exp(-tt*(1/d))*a
    s+= rng.standard_normal(n)*np.exp(-tt*30)*0.3
    add(s,st,1.0,0)
accent(35.0)
# master: gentle fade out, normalize, soft clip
m=(L+R)/2
fade=np.ones(N); fi=int(2.5*SR); fade[-fi:]=np.linspace(1,0,fi)**1.5; fade[:int(1.5*SR)]=np.linspace(0,1,int(1.5*SR))
L=np.nan_to_num(L*fade,nan=0.0,posinf=0.0,neginf=0.0); R=np.nan_to_num(R*fade,nan=0.0,posinf=0.0,neginf=0.0)
peak=max(np.nanpercentile(np.abs(L),99.99),np.nanpercentile(np.abs(R),99.99),1e-6); L=L/peak*0.82; R=R/peak*0.82
st=np.stack([L,R],axis=1)
st=np.nan_to_num(st,nan=0.0,posinf=0.0,neginf=0.0); st=np.clip(st,-1,1)
st.tofile("/workspace/build/stereo.raw")
print("audio raw ok", st.shape)
