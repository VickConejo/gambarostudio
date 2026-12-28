#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GAMBARO STUDIO — Brand Film  (1080x1920 @30fps, ~43s)
Renderer: Python + Pillow -> PNG frames -> ffmpeg
Official identity: #FBEBDC creme / #0D0A0B tinta / #F64301 faísca / #6D18C1 violeta / #F62151 rosa
Fonts: Outfit (títulos) + DM Sans (textos/rótulos). Logo oficial intacta.
"""
import os, math, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30
DUR = 43.0
N = int(DUR * FPS)
OUT = "/workspace/build/frames"
os.makedirs(OUT, exist_ok=True)

# ---------------- palette ----------------
CREME   = (251, 235, 220)   # FBEBDC
TINTA   = (13, 10, 11)      # 0D0A0B
FAISCA  = (246, 67, 1)      # F64301
VIOLETA = (109, 24, 193)    # 6D18C1
ROSA    = (246, 33, 81)     # F62151
CREME_D = (238, 216, 192)

def lerp(a, b, t): return a + (b - a) * t
def clamp(x, lo=0.0, hi=1.0): return max(lo, min(hi, x))
def mixc(c1, c2, t): return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))

def e_out(t):   t=clamp(t); return 1-(1-t)**3
def e_io(t):    t=clamp(t); return t*t*(3-2*t)
def e_back(t):  # gentle overshoot
    t=clamp(t); c1,c3=1.201,2.201
    return 1 + c1*(t-1)**3 + c3*(t-1)**2 if t>=0 else 0
def seg(t, a, b): return clamp((t-a)/(b-a)) if b>a else 0.0

# ---------------- fonts ----------------
FD = "/workspace/fonts/"
_fc = {}
def font(path, size):
    k=(path,size)
    if k not in _fc: _fc[k]=ImageFont.truetype(path, size)
    return _fc[k]
OF  = lambda s: font(FD+"Outfit-Bold.ttf", s)
OM  = lambda s: font(FD+"Outfit-Medium.ttf", s)
OSB = lambda s: font(FD+"Outfit-SemiBold.ttf", s)
DR  = lambda s: font(FD+"DMSans-Regular.ttf", s)
DMED= lambda s: font(FD+"DMSans-Medium.ttf", s)
DB  = lambda s: font(FD+"DMSans-Bold.ttf", s)

def draw_spaced(d, xy, text, fnt, fill, tracking=0):
    x,y = xy
    for ch in text:
        d.text((x,y), ch, font=fnt, fill=fill)
        x += d.textlength(ch, font=fnt) + tracking
    return x - tracking - xy[0]

def spaced_w(d, text, fnt, tracking=0):
    return sum(d.textlength(c, font=fnt)+tracking for c in text) - tracking

# ---------------- brand assets ----------------
LOGO_RAW = Image.open("/workspace/LOGO GAMBARO TRANSPARENTE.png").convert("RGBA")
LX0,LY0,LX1,LY1 = 188,117,2040,554          # full bbox
GX0,GY0,GX1,GY1 = 355,285,600,503           # glow (sparkle) bbox
GCX, GCY = (GX0+GX1)/2, (GY0+GY1)/2         # sparkle center in logo coords

_logo_cache={}
def logo_scaled(w):
    if w in _logo_cache: return _logo_cache[w]
    h = int(LOGO_RAW.height * w / LOGO_RAW.width)
    im = LOGO_RAW.resize((w,h), Image.LANCZOS)
    _logo_cache[w]=(im,h)
    return im,h

# white version for dark scenes (keep glow colors)
_a=np.array(LOGO_RAW)
_white=_a.copy(); _white[...,:3]=255
WHITE_LOGO_RAW = Image.fromarray(_white, "RGBA")
def logo_white_scaled(w):
    h = int(WHITE_LOGO_RAW.height * w / WHITE_LOGO_RAW.width)
    return WHITE_LOGO_RAW.resize((w,h), Image.LANCZOS), h

# pre-render soft halo (additive light behind the sparkle)
def make_halo(size, color, blur):
    im = Image.new("RGBA",(size,size),(0,0,0,0))
    dd = ImageDraw.Draw(im)
    c=size//2; r=int(size*0.16)
    dd.ellipse((c-r,c-r*1.7,c+r*1.7,c+r), fill=color+(255,))
    dd.ellipse((c-r*1.7,c-r,c+r,c+r*1.7), fill=color+(255,))
    dd.ellipse((c-int(r*.55),c-int(r*.55),c+int(r*.55),c+int(r*.55)), fill=(255,240,220,255))
    return im.filter(ImageFilter.GaussianBlur(blur))
HALO_O = make_halo(700, FAISCA, 90)
HALO_S = make_halo(420, (255,150,60), 40)

def paste_logo(canvas, w, cx, cy, t_now, alpha=1.0, white=False, glow_boost=1.0):
    """Paste official logo centered at (cx,cy); additive pulsing halo behind sparkle."""
    src = logo_white_scaled(w) if white else logo_scaled(w)
    lim, lh = src
    s = w / LOGO_RAW.width
    ox, oy = int(cx - w/2), int(cy - lh/2)
    # halo position (sparkle center)
    hx, hy = ox + GCX*s, oy + GCY*s
    pulse = (0.5 + 0.5*math.sin(t_now*2*math.pi*0.9))
    # halo sized relative to sparkle extent on screen
    gw = (GX1-GX0)*s
    base = int(gw*1.9)
    inten = min(1.0, glow_boost*(0.5+0.5*pulse))
    for halo, mul in ((HALO_S,1.15),(HALO_O,2.1)):
        hsz = max(40,int(base*mul*(0.9+0.18*pulse)))
        hh = halo.resize((hsz,hsz), Image.BILINEAR)
        aa = np.array(hh)
        aa[...,3] = (aa[...,3]*inten*alpha).astype(np.uint8)
        canvas.alpha_composite(Image.fromarray(aa),(int(hx-hsz/2), int(hy-hsz/2)))
    if alpha < 1.0:
        lim = lim.copy()
        A = np.array(lim); A[...,3] = (A[...,3]*alpha).astype(np.uint8)
        lim = Image.fromarray(A)
    canvas.alpha_composite(lim, (ox, oy))
    return (ox,oy,w,lh)

# ---------------- ribbons (curvas em ponta) ----------------
RIB_IMGS=[]
def load_ribbons():
    global RIB_IMGS
    for tf in [0,2,4,6]:
        im = Image.open(f"/workspace/frames/ref_{tf}.png").convert("RGB").resize((W,H), Image.LANCZOS)
        a=np.array(im).astype(int)
        r,g,b=a[...,0],a[...,1],a[...,2]
        sat=a.max(axis=2)-a.min(axis=2)
        mask=((sat>48)&(r>140)&(~((r>200)&(g>170)&(b>140))))|((sat>60)&(b>120)&(r<150))
        m=Image.fromarray((mask*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))
        ma=np.array(m)
        ma[ma<110]=0; ma=(ma.astype(float)*1.7).clip(0,255).astype(np.uint8)
        rgba=np.dstack([np.array(im),ma])
        RIB_IMGS.append(Image.fromarray(rgba,"RGBA"))
load_ribbons()

def ribbon_layer(idx, t, opacity=1.0, drift=(0,0), scale=1.0):
    im = RIB_IMGS[idx % len(RIB_IMGS)]
    if scale!=1.0:
        im = im.resize((int(W*scale),int(H*scale)), Image.BILINEAR)
    if opacity<1.0:
        a=np.array(im); a[...,3]=(a[...,3]*opacity).astype(np.uint8); im=Image.fromarray(a)
    return im, drift

# small hand-drawn flowing curve (for scenes without photo ribbons)
def flow_curve(d, pts, width, color, steps=64):
    # cubic bezier chain via sampling
    def bez(pts,u):
        P=[p for p in pts]
        while len(P)>1:
            P=[(lerp(P[i][0],P[i+1][0],u), lerp(P[i][1],P[i+1][1],u)) for i in range(len(P)-1)]
        return P[0]
    prev=None
    for i in range(steps+1):
        u=i/steps
        p=bez(pts,u)
        if prev: d.line([prev,p], fill=color, width=width, joint="curve")
        prev=p

def sparkle(d, cx, cy, r, color, a=1.0, points=4):
    """four-point star (brand signature)."""
    if a<=0: return
    col=tuple(int(c*a) for c in color)+(255,) if False else (color[0],color[1],color[2])
    al=int(255*a)
    tip = [(cx, cy-r),(cx+r*0.18, cy-r*0.18),(cx+r, cy),(cx+r*0.18, cy+r*0.18),
           (cx, cy+r),(cx-r*0.18, cy+r*0.18),(cx-r, cy),(cx-r*0.18, cy-r*0.18)]
    return tip, al

def draw_sparkle_rgba(layer, cx, cy, r, color, a):
    if a<=0.01 or r<=1: return
    tip = [(cx, cy-r),(cx+r*0.16, cy-r*0.16),(cx+r, cy),(cx+r*0.16, cy+r*0.16),
           (cx, cy+r),(cx-r*0.16, cy+r*0.16),(cx-r, cy),(cx-r*0.16, cy-r*0.16)]
    dd=ImageDraw.Draw(layer)
    dd.polygon(tip, fill=color+(int(230*a),))
    core=max(1,int(r*0.10))
    dd.ellipse((cx-core,cy-core,cx+core,cy+core), fill=(255,245,235,int(255*a)))

# dotted grid
def dots(d, x0,y0,x1,y1, step, color, a=1.0, rad=2):
    col=color+(int(120*a),)
    for yy in range(y0,y1,step):
        for xx in range(x0,x1,step):
            d.ellipse((xx-rad,yy-rad,xx+rad,yy+rad), fill=col)

# rounded rect helper
def rr(d, box, rad, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=rad, fill=fill, outline=outline, width=width)

# ================= UI MOCKUP BUILDERS =================
def chrome_bar(d, x,y,w,h, url="gambaro.studio"):
    rr(d,(x,y,x+w,y+h), 14, fill=(246,238,229,255))
    for i,c in enumerate([(255,95,86),(255,189,46),(39,201,63)]):
        cx=x+26+i*26; cy=y+h/2
        d.ellipse((cx-6,cy-6,cx+6,cy+6), fill=c+(255,))
    rr(d,(x+96,y+10,x+w-16,y+h-10), 10, fill=(255,255,255,255))
    d.text((x+116,y+h/2-11), url, font=DR(19), fill=(120,110,105,255))

def ui_block_site(d, x,y,w,h, t, accent=FAISCA, hero=TINTA, label="GAMBARO"):
    """editorial website layout inside box (top bar y offset applied by caller)"""
    rnd = (math.sin(t*1.4)*0.5+0.5)
    # nav
    d.text((x+34,y+26), label, font=OSB(26), fill=TINTA+(255,))
    for i in range(3):
        rr(d,(x+w-300+i*88, y+34, x+w-300+i*88+64, y+42), 4, fill=(150,140,135,255))
    d.rounded_rectangle((x+w-92,y+22,x+w-30,y+54), 16, outline=accent+(255,), width=3)
    # hero band
    hh = int(h*0.40)
    rr(d,(x+30,y+74,x+w-30,y+74+hh), 18, fill=hero+(255,))
    # headline lines
    lw=[0.78,0.55,0.40]
    for i,f_ in enumerate(lw):
        yy=y+110+i*44
        rr(d,(x+64,yy,x+64+int((w-160)*f_*rnd if i==2 else (w-160)*f_),yy+22), 10,
           fill=(CREME if hero==TINTA else TINTA)+(255,))
    # accent button
    bw=int(150*e_out(seg(t,0.4,1.0)))
    rr(d,(x+64,y+74+hh-64,x+64+bw,y+74+hh-24), 20, fill=accent+(255,))
    # sparkle deco in hero
    draw_sparkle_rgba(None,d,x+w-150,y+120,26*(0.6+0.4*rnd),accent,0.9) if False else None
    tip=None
    # cards row
    cw=(w-30*2-24*3)/3
    for i in range(3):
        cx=x+30+i*(cw+24)
        appear=e_out(seg(t,0.25+i*0.12,0.75+i*0.12))
        if appear<=0.01: continue
        cy0=y+90+hh+26
        ch_=int((h-hh-150)*appear)
        rr(d,(cx,cy0,cx+cw,cy0+max(0,ch_)), 14, fill=(255,255,255,255), outline=(233,220,206,255), width=2)
        if ch_>90:
            d.rectangle((cx+14,cy0+14,cx+cw-14,cy0+58), fill=mixc(CREME_D,(255,255,255),0.35)+(255,))
            rr(d,(cx+14,cy0+14,cx+cw-14,cy0+58), 8, fill=[FAISCA,VIOLETA,ROSA][i]+(255,))
            rr(d,(cx+14,cy0+72,cx+cw-40,cy0+82), 5, fill=(190,180,172,255))
            rr(d,(cx+14,cy0+92,cx+cw-70,cy0+102), 5, fill=(205,196,188,255))

def draw_sparkle_d(d,cx,cy,r,color,a):
    if a<=0.01 or r<=1: return
    tip=[(cx,cy-r),(cx+r*0.16,cy-r*0.16),(cx+r,cy),(cx+r*0.16,cy+r*0.16),
         (cx,cy+r),(cx-r*0.16,cy+r*0.16),(cx-r,cy),(cx-r*0.16,cy-r*0.16)]
    d.polygon(tip, fill=color+(int(235*a),))

def ui_block_landing(d,x,y,w,h,t):
    rr(d,(x,y,x+w,y+h),22, fill=(255,255,255,255))
    d.rectangle((x,y+int(h*0.52),x+w,y+h), fill=TINTA+(255,))
    # top badge
    rr(d,(x+40,y+34,x+210,y+70),18, fill=FAISCA+(60,255) if False else mixc(CREME,FAISCA,0.25)+(255,))
    d.text((x+58,y+41),"LANÇAMENTO",font=DB(19),fill=FAISCA+(255,))
    lw=[0.8,0.62,0.45]
    for i,f_ in enumerate(lw):
        rr(d,(x+40,y+104+i*40,x+40+int((w-120)*f_),y+104+i*40+20),9,fill=TINTA+(255,))
    # countdown pills
    pw=(w-80-3*16)/4
    for i in range(4):
        px=x+40+i*(pw+16); py=y+int(h*0.52)+34
        rr(d,(px,py,px+pw,py+74),12,fill=(255,255,255,255))
        d.text((px+pw/2-16,py+14),"0"+str(i+1) if i<3 else "07",font=OF(40),fill=TINTA+(255,))
        rr(d,(px+16,py+60,px+pw-16,py+66),3,fill=(200,190,182,255))
    # CTA
    bw=int((w-80)*e_out(seg(t,0.3,0.9)))
    rr(d,(x+40,y+h-92,x+40+bw,y+h-30),30,fill=FAISCA+(255,))
    if bw>300: d.text((x+40+bw/2-120,y+h-80),"AGENDAR AGENCIA",font=DB(24),fill=(255,255,255,255))

def ui_brand_system(d,x,y,w,h,t):
    rr(d,(x,y,x+w,y+h),22, fill=CREME+(255,), outline=(233,220,206,255), width=2)
    pad=36
    # type specimen
    d.text((x+pad,y+pad),"Ag",font=OF(96),fill=TINTA+(255,))
    d.text((x+pad+190,y+pad+64),"Aa Bb Cc 0123",font=DR(30),fill=TINTA+(210,))
    d.text((x+pad+190,y+pad+112),"Outfit · DM Sans",font=DMED(22),fill=VIOLETA+(255,))
    rr(d,(x+pad,y+200,x+w-pad,y+202),1,fill=(220,208,196,255))
    # swatches
    cols=[CREME,TINTA,FAISCA,VIOLETA,ROSA]
    names=["#FBEBDC","#0D0A0B","#F64301","#6D18C1","#F62151"]
    sw=(w-pad*2-4*14)/5
    for i,c in enumerate(cols):
        sx=x+pad+i*(sw+14); sy=y+226
        ap=e_out(seg(t,0.15+i*0.08,0.6+i*0.08))
        sh=int(120*ap)
        rr(d,(sx,sy,sx+sw,sy+sh),10,fill=c+(255,),outline=(214,200,188,255),width=2)
        if ap>0.9:
            d.text((sx+2,sy+130),names[i],font=DR(16),fill=TINTA+(200,))
    # logo chip
    ap=e_out(seg(t,0.5,1.0))
    if ap>0.02:
        lw_=int(240*ap)
        tmp=Image.new("RGBA",(lw_,int(lw_*LOGO_RAW.height/LOGO_RAW.width)),(0,0,0,0))
        limg,_=logo_scaled(lw_)
        tmp.alpha_composite(limg,(0,0))
        d._image.paste(tmp,(x+pad,int(y+h-190)),tmp)

def ui_motion_panel(d,x,y,w,h,t):
    rr(d,(x,y,x+w,y+h),22, fill=TINTA+(255,))
    # timeline
    ty=y+h-120
    rr(d,(x+30,ty,x+w-30,ty+8),4,fill=(60,52,54,255))
    prog=e_out(clamp(t))* (w-90)
    rr(d,(x+30,ty-3,x+34+prog,ty+11),5,fill=FAISCA+(255,))
    for i in range(4):
        kx=x+30+i*(w-90)/3
        rr(d,(kx-3,ty-16,kx+3,ty+24),3,fill=(90,80,82,255))
    # keyframe diamonds
    for i in range(3):
        kx=x+80+i*((w-160)/2); ky=ty-46
        s=9; d.polygon([(kx,ky-s),(kx+s,ky),(kx,ky+s),(kx-s,ky)],fill=ROSA+(255,))
    # animated word "MOTION" letters rising
    word="MOTION"
    fx=x+56; base=y+150
    for i,ch in enumerate(word):
        rise=(math.sin(t*3-i*0.6)*0.5+0.5)
        yy=base-int(38*rise)
        col=[FAISCA,ROSA,VIOLETA,FAISCA,ROSA,VIOLETA][i]
        d.text((fx+i*88,yy),ch,font=OF(84),fill=col+(255,))
    rr(d,(x+56,y+280,x+56+int((w-112)*clamp(t*1.2)),y+300),10,fill=(255,255,255,255))
    d.text((x+56,y+330),"keyframes · easing · timing",font=DR(26),fill=CREME+(180,))

def phone_mock(d, x, y, w, h, t, kind="site", accent=FAISCA):
    rr(d,(x,y,x+w,y+h),36, fill=TINTA+(255,))
    ix,iy,ih = x+12,y+12,h-24
    iw=w-24
    rr(d,(ix,iy,ix+iw,iy+ih),26, fill=CREME+(255,))
    # notch
    nw=int(iw*0.34)
    rr(d,(ix+(iw-nw)/2,iy+10,ix+(iw+nw)/2,iy+26),8,fill=TINTA+(255,))
    py=iy+44
    if kind=="site":
        d.text((ix+22,py),"Gambaro",font=OSB(24),fill=TINTA+(255,))
        rr(d,(ix+iw-58,py+4,ix+iw-22,py+28),12,outline=accent+(255,),width=3)
        py+=48
        rr(d,(ix+22,py,ix+iw-22,py+int(ih*0.34)),14,fill=TINTA+(255,))
        for i in range(3):
            f_=[0.8,0.6,0.42][i]
            rr(d,(ix+40,py+26+i*30,ix+40+int((iw-100)*f_),py+26+i*30+14),7,fill=CREME+(255,))
        rr(d,(ix+40,py+int(ih*0.34)-46,ix+40+int((iw-90)*e_out(seg(t,0.3,0.9))),py+int(ih*0.34)-10),18,fill=accent+(255,))
        py+=int(ih*0.34)+24
        cw=(iw-66)/2
        for i in range(2):
            rr(d,(ix+22+i*(cw+22),py,ix+22+i*(cw+22)+cw,py+120),12,fill=(255,255,255,255),outline=(230,216,202,255),width=2)
            rr(d,(ix+36+i*(cw+22),py+16,ix+cw+i*(cw+22)-8,py+52),8,fill=[FAISCA,VIOLETA][i]+(255,))
            rr(d,(ix+36+i*(cw+22),py+66,ix+cw+i*(cw+22)-30,py+76),5,fill=(200,190,182,255))
            rr(d,(ix+36+i*(cw+22),py+86,ix+cw+i*(cw+22)-46,py+96),5,fill=(210,200,192,255))
    elif kind=="landing":
        rr(d,(ix+22,py,ix+iw-22,py+int(ih*0.42)),14,fill=ROSA+(255,))
        d.text((ix+40,py+18),"SEU NEGÓCIO",font=OF(30),fill=(255,255,255,255))
        d.text((ix+40,py+56),"NO AR EM 3 DIAS",font=OM(24),fill=(255,255,255,230))
        py+=int(ih*0.42)+20
        for i in range(3):
            rr(d,(ix+22,py,ix+iw-22,py+58),12,fill=(255,255,255,255))
            rr(d,(ix+38,py+16,ix+96,py+42),8,fill=[FAISCA,VIOLETA,ROSA][i]+(255,))
            rr(d,(ix+112,py+20,ix+iw-60,py+30),5,fill=(195,185,178,255))
            py+=74
        rr(d,(ix+22,py+8,ix+iw-22,py+62),26,fill=FAISCA+(255,))
    else: # brand
        d.text((ix+22,py),"Identidade",font=OF(30),fill=TINTA+(255,))
        py+=64
        cols=[TINTA,FAISCA,VIOLETA,ROSA,CREME_D]
        sw=(iw-44-4*10)/5
        for i,c in enumerate(cols):
            rr(d,(ix+22+i*(sw+10),py,ix+22+i*(sw+10)+sw,py+84),10,fill=c+(255,),outline=(220,206,194,255),width=2)
        py+=110
        rr(d,(ix+22,py,ix+iw-22,py+int(ih*0.24)),14,fill=(255,255,255,255))
        d.text((ix+40,py+22),"Aa",font=OF(56),fill=TINTA+(255,))
        rr(d,(ix+120,py+34,ix+iw-50,py+44),6,fill=(205,195,188,255))
        rr(d,(ix+120,py+58,ix+iw-90,py+68),6,fill=(215,206,198,255))

# reveal helpers ------------------------------------------------------
def masked_paste(base, layer_img, box, reveal_t, radius=22):
    """paste layer clipped to growing height from bottom of composition region"""
    pass

def vignette_light(base, cx, cy, radius, strength):
    lum = Image.new("L", base.size, 0)
    dl = ImageDraw.Draw(lum)
    dl.ellipse((cx-radius,cy-radius,cx+radius,cy+radius), fill=int(255*strength))
    lum = lum.filter(ImageFilter.GaussianBlur(radius*0.45))
    white = Image.new("RGBA", base.size, (255,250,244,255))
    white.putalpha(lum)
    base.alpha_composite(white)

# ================= SCENES =================
MX = 96  # editorial margin

def scene01(t, base, d):
    """0-5s opening: creme, curves enter corners, sparkles, DESIGN COM IDENTIDADE."""
    # corner curve bands (vector, on-palette)
    a1=e_out(seg(t,0.1,1.4)); a2=e_out(seg(t,0.5,1.8)); a3=e_out(seg(t,0.9,2.2))
    L=Image.new("RGBA",(W,H),(0,0,0,0)); dl=ImageDraw.Draw(L)
    if a1>0:
        off=(1-a1)*600
        flow_curve(dl,[(-380+off,H+120),(W*0.25+off,H-520),(W*0.75,H-300-off*0.4),(W+380,H-760)],58,mixc(FAISCA,ROSA,0.35),steps=48)
        flow_curve(dl,[(-380+off,H+260),(W*0.3+off,H-380),(W*0.8,H-160-off*0.3),(W+380,H-600)],26,VIOLETA,steps=48)
    if a2>0:
        off=(1-a2)*700
        flow_curve(dl,[(W+380-off,-160),(W*0.7-off,360),(W*0.25,240+off*0.2),(-380,520)],46,FAISCA,steps=48)
    if a3>0:
        off=(1-a3)*500
        flow_curve(dl,[(-300+off,-260),(W*0.4,120-off*0.3),(W,60),(W+300,300)],22,ROSA,steps=40)
    L=L.filter(ImageFilter.GaussianBlur(0.6))
    base.alpha_composite(L)
    # sparkles
    sp=[(W-210,330,26,FAISCA,0.6),(W-150,420,14,VIOLETA,1.1),(220,1420,20,ROSA,0.2),
        (W-260,1520,30,FAISCA,1.5),(330,300,12,VIOLETA,2.0)]
    for sx,sy,sr,sc,ph in sp:
        a=(math.sin(t*2+ph)*0.5+0.5)*e_out(seg(t,0.8,1.6))
        draw_sparkle_rgba(None,None,None,0,0,0) if False else None
        draw_sparkle_d(d,sx,sy,sr*(0.75+0.35*a),sc,a*0.95)
    # eyebrow label
    ay=e_out(seg(t,1.0,1.7)); dy=(1-ay)*30
    d.text((MX,700+dy),"GAMBARO STUDIO",font=DB(30),fill=TINTA+(int(200*ay),),)
    dl2=draw_sparkle_d(d,MX+spaced_w(d,"GAMBARO STUDIO",DB(30))+40,700+14+dy,12,FAISCA,ay)
    # big kinetic line: "DESIGN" / "COM IDENTIDADE."
    words=[("DESIGN",0.9,OF,150,TINTA),("COM IDENTIDADE.",1.5,OF,96,FAISCA)]
    yy=760
    for wd,t0,ft,sz,col in words:
        ap=e_back(seg(t,t0,t0+0.9)); sl=(1-min(1,seg(t,t0,t0+0.9)))*80
        if ap>0.01:
            d.text((MX-sl,yy),wd,font=ft(sz),fill=col+(255,))
        yy+= sz+46
    # thin rule grows
    rw=int((W-2*MX)*e_out(seg(t,2.2,3.2)))
    d.rectangle((MX,1180,MX+rw,1184),fill=TINTA+(255,))
    # subtle bottom ribbon photo peek
    rp=e_out(seg(t,2.6,4.0))
    if rp>0.02:
        rib,_=ribbon_layer(1,rp,opacity=0.9*rp)
        crop_h=int(360*rp)
        base.alpha_composite(rib.crop((0,H-crop_h,W,H)),(0,H-crop_h))

def scene02(t, base, d):
    """5-12s quem somos: logo animada + estratégia/design/tecnologia."""
    # background dotted grid
    ga=e_out(seg(t,0.2,1.0))
    dots(d,MX-30,240,W-MX+30,760,64,TINTA,ga*0.5,2)
    # logo entrance: wipe from left with mask
    lp=e_out(seg(t,0.3,1.6))
    lw=int(880*lerp(0.92,1.0,lp))
    if lp>0.02:
        # build logo on its own layer with wipe mask
        lh=int(lw*LOGO_RAW.height/LOGO_RAW.width)
        lx,ly=(W-lw)//2, 300
        tmp=Image.new("RGBA",(lw+300,lh+300),(0,0,0,0))
        paste_logo(tmp,lw,150+lw/2,150+lh/2,t+5,alpha=1.0)
        mask=Image.new("L",tmp.size,0)
        dm=ImageDraw.Draw(mask)
        wipe=lp*(tmp.width+120)-60
        dm.rectangle((0,0,wipe,tmp.height),fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(18))
        tmp.putalpha(Image.fromarray(np.minimum(np.array(tmp)[...,3],np.array(mask))))
        base.alpha_composite(tmp,(lx-150,ly-150))
    # studio descriptor
    ap=e_out(seg(t,1.4,2.2))
    d.text((MX,760+(1-ap)*24),"estúdio criativo digital",font=DMED(34),fill=TINTA+(int(220*ap),))
    # three stacked words left-aligned
    trio=[("ESTRATÉGIA.",0.6,FAISCA),("DESIGN.",1.1,VIOLETA),("TECNOLOGIA.",1.6,ROSA)]
    yy=880
    for wd,t0,col in trio:
        a=e_out(seg(t,t0,t0+0.8)); sl=(1-a)*70
        if a>0.01:
            d.rectangle((MX-28,yy+18,MX-10,yy+18+int(44*a)),fill=col+(255,))
            d.text((MX+sl,yy),wd,font=OF(84),fill=TINTA+(255,))
        yy+=120
    # right side mini interface card sliding
    ca=e_out(seg(t,1.8,2.8))
    if ca>0.02:
        cx=W-MX-300+(1-ca)*260
        rr(d,(cx,1330,cx+300,1330+300),20,fill=(255,255,255,255),outline=(233,220,206,255),width=2)
        rr(d,(cx+20,1350,cx+280,1350+120),12,fill=TINTA+(255,))
        draw_sparkle_d(d,cx+250,1380,16,FAISCA,ca)
        rr(d,(cx+20,1490,cx+200,1502),6,fill=(205,195,188,255))
        rr(d,(cx+20,1516,cx+240,1528),6,fill=(215,206,198,255))
        rr(d,(cx+20,1560,cx+150,1600),20,fill=FAISCA+(255,))
    # sentence
    sa=e_out(seg(t,2.6,3.6))
    d.text((MX,1690+(1-sa)*20),"estratégia + design + tecnologia",font=DR(28),fill=TINTA+(int(170*sa),))
    d.text((MX,1730+(1-sa)*20),"experiências que conectam marcas e pessoas",font=DR(28),fill=TINTA+(int(170*sa),))

def scene03(t, base, d, idx, total_start):
    """12-25s serviços: 4 blocos de ~3.25s"""
    label=["WEB DESIGN","LANDING PAGES","BRAND IDENTITY","MOTION DESIGN"][idx]
    num=f"0{idx+1}"
    # background alternating creme / tinta
    dark = idx in (0,3)
    if dark:
        d.rectangle((0,0,W,H),fill=TINTA+(255,))
        txtcol=CREME
    else:
        d.rectangle((0,0,W,H),fill=CREME+(255,))
        txtcol=TINTA
    ph=e_out(seg(t,0.0,0.7))
    if ph>0.02:
        rib,_=ribbon_layer(idx+ (0 if idx<2 else 1), t+total_start, opacity=0.85*ph, scale=1.06)
        # mask: fade edges + slide-in from right (mask moves with image)
        mw,mh=rib.size
        mk=np.zeros((mh,mw),np.float32)
        yy,xg=np.mgrid[0:mh,0:mw]
        edge=np.minimum(np.minimum(xg,mw-xg)/140.0,(mh-yy)/220.0).clip(0,1)
        edge=np.minimum(edge,(yy-0)/160.0).clip(0,1)
        slide=(xg-(1-ph)*mw*0.55)/(mw*0.45)
        mk=edge*np.clip(slide,0,1)
        A=np.array(rib).astype(np.float32)
        A[...,3]=A[...,3]*mk*ph
        base.alpha_composite(Image.fromarray(A.astype(np.uint8),"RGBA"),(0,-40+int(ph*40)))
    # header
    ha=e_out(seg(t,0.15,0.9))
    d.text((MX,150+(1-ha)*30),num,font=OF(64),fill=(FAISCA if not dark else ROSA)+(255,))
    d.text((MX+120,180+(1-ha)*30),"SERVIÇO",font=DB(26),fill=txtcol+(int(150*ha),))
    # service title big
    ta=e_back(seg(t,0.35,1.15)); sl=(1-min(1,seg(t,0.35,1.15)))*90
    d.text((MX-sl,260),label,font=OF(88),fill=txtcol+(255,))
    d.rectangle((MX,380,MX+int(300*e_out(seg(t,0.5,1.2))),386),fill=FAISCA+(255,))
    # desktop mockup
    dx,dy_,dw,dh = MX-30, 470, W-2*(MX-30), 620
    ma=e_out(seg(t,0.5,1.3)); lift=int((1-ma)*120)
    if ma>0.02:
        # shadow
        shd=Image.new("RGBA",(dw+40,dh+80),(0,0,0,0)); ds=ImageDraw.Draw(shd)
        ds.rounded_rectangle((20,30,20+dw,30+dh),24,fill=(0,0,0,int(70*ma)))
        shd=shd.filter(ImageFilter.GaussianBlur(22))
        base.alpha_composite(shd,(dx-20,dy_-30+lift))
        mm=Image.new("RGBA",(dw,dh),(0,0,0,0)); dm=ImageDraw.Draw(mm)
        chrome_bar(dm,dx,dy_+lift,dw,64,url={0:"studio-gambaro.com.br",1:"landing.gambaro.com.br",2:"brand.gambaro.com.br",3:"motion.gambaro.com.br"}[idx])
        inner_t=e_out(seg(t,0.8,2.4))
        if idx==0: ui_block_site(dm,dx,dy_+lift+64,dw,dh-64,inner_t,accent=FAISCA,hero=(TINTA if not dark else CREME))
        elif idx==1: ui_block_landing(dm,dx+10,dy_+lift+74,dw-20,dh-94,inner_t)
        elif idx==2: ui_brand_system(dm,dx+10,dy_+lift+74,dw-20,dh-94,inner_t)
        else: ui_motion_panel(dm,dx+10,dy_+lift+74,dw-20,dh-94,inner_t)
        base.alpha_composite(mm,(0,0))
    # phone mockup overlapping bottom-right
    pa=e_out(seg(t,1.0,1.8)); plift=int((1-pa)*160)
    if pa>0.02:
        pm=Image.new("RGBA",(W,H),(0,0,0,0)); dp=ImageDraw.Draw(pm)
        pw,phh=300,620
        px,py=W-MX-pw+30, dy_+dh-160+plift
        shd=Image.new("RGBA",(pw+60,phh+60),(0,0,0,0)); dsh=ImageDraw.Draw(shd)
        dsh.rounded_rectangle((30,20,30+pw,20+phh),36,fill=(0,0,0,int(90*pa)))
        shd=shd.filter(ImageFilter.GaussianBlur(18))
        base.alpha_composite(shd,(px-30,py-20))
        phone_mock(dp,px,py,pw,phh,pa,kind={0:"site",1:"landing",2:"brand",3:"site"}[idx],
                   accent=[FAISCA,ROSA,VIOLETA,FAISCA][idx])
        base.alpha_composite(pm,(0,0))
    # caption bullets left
    caps=[["sites institucionais","e-commerce leve"],["conversão","alta performance"],
          ["sistema de marca","tipografia & cor"],["cinemagraph","transições próprias"]][idx]
    for i,cp in enumerate(caps):
        a=e_out(seg(t,1.4+i*0.25,2.1+i*0.25))
        if a>0.02:
            d.text((MX,1240+i*54+(1-a)*20),"— "+cp,font=DR(30),fill=txtcol+(int(200*a),))
    # progress ticks bottom
    for i in range(4):
        tw=140
        x0=MX+i*(tw+24)
        d.rectangle((x0,1820,x0+tw,1828),fill=txtcol+(60,))
        fpc=clamp((t-total_start-0.3)/2.6) if i==idx else (1 if i<idx else 0)
        d.rectangle((x0,1820,x0+int(tw*fpc),1828),fill=FAISCA+(255,))

def scene04(t, base, d):
    """25-34s propósito: projetos em mockups, zoom, YOUR BRAND..."""
    d.rectangle((0,0,W,H),fill=CREME+(255,))
    # slow zoom composition of two screens over ribbon bg
    z=1.0+0.06*t
    rib,_=ribbon_layer(2, t+25, opacity=0.5)
    ribz=rib.resize((int(W*z),int(H*z)),Image.BILINEAR)
    ox=(int(W*z)-W)//2; oy=(int(H*z)-H)//2
    rc=ribz.crop((ox,oy,ox+W,oy+H))
    mk=np.array(rc)[...,3].astype(np.float32)
    yy,xg=np.mgrid[0:H,0:W]
    edge=np.minimum(np.minimum(xg,W-xg)/180.0,np.minimum(yy,H-yy)/180.0).clip(0,1)
    mk=mk*(edge**1.2)
    A=np.array(rc).copy(); A[...,3]=mk.astype(np.uint8)
    base.alpha_composite(Image.fromarray(A,"RGBA"),(0,0))
    veil=Image.new("RGBA",(W,H),CREME+(170,)); base.alpha_composite(veil)
    # big statement stack (left aligned)
    lines=[("SUA MARCA.",0.2,TINTA),("SUA IDENTIDADE.",0.7,FAISCA),("SUA PRESENÇA.",1.2,VIOLETA)]
    yy=300
    for wd,t0,col in lines:
        a=e_back(seg(t,t0,t0+0.9)); sl=(1-min(1,seg(t,t0,t0+0.9)))*100
        d.text((MX-sl,yy),wd,font=OF(92),fill=col+(255,))
        yy+=130
    # project window floating (desktop) with parallax
    pa=e_out(seg(t,0.6,1.6)); lift=(1-pa)*140
    wx,wy,ww,wh = MX-20, 800+lift, W-2*MX+40, 560
    m=Image.new("RGBA",(W,H),(0,0,0,0)); dm=ImageDraw.Draw(m)
    chrome_bar(dm,wx,wy,ww,60,url="projeto-seleto.com.br")
    ui_block_site(dm,wx,wy+60,ww,wh-60,e_out(seg(t,1.0,3.0)),accent=VIOLETA,hero=TINTA,label="SELETO")
    m=m.filter(ImageFilter.GaussianBlur(0.4))
    base.alpha_composite(m,(0,0))
    # phone floating left-bottom with counter-motion
    pb=e_out(seg(t,1.2,2.2)); pl=(1-pb)*180
    pm=Image.new("RGBA",(W,H),(0,0,0,0)); dp=ImageDraw.Draw(pm)
    phone_mock(dp,MX+40,1180+pl,280,580,pb,kind="landing",accent=ROSA)
    base.alpha_composite(pm,(0,0))
    # close-up detail card right: typography zoom
    pc=e_out(seg(t,2.0,3.0))
    if pc>0.02:
        zx,zw=W-MX-330,330
        rr(d,(zx,1230+ (1-pc)*120,zx+zw,1230+(1-pc)*120+330),20,fill=(255,255,255,255),outline=(233,220,206,255),width=2)
        d.text((zx+26,1256+(1-pc)*120),"Aa",font=OF(120),fill=TINTA+(255,))
        for i in range(4):
            rr(d,(zx+200,1276+i*34+(1-pc)*120,zx+zw-26,1284+i*34+(1-pc)*120),4,fill=(200,190,182,255))
        pal=[FAISCA,VIOLETA,ROSA,TINTA]
        for i,c in enumerate(pal):
            rr(d,(zx+26+i*72,1466+(1-pc)*120,zx+26+i*72+58,1516+(1-pc)*120),10,fill=c+(255,))
    # micro captions
    ca=e_out(seg(t,2.6,3.6))
    d.text((MX,1800+(1-ca)*16),"comunicar valor · transmitir profissionalismo",font=DR(28),fill=TINTA+(int(190*ca),))

def scene05(t, base, d):
    """34-43s final reveal: fade to tinta, logo branca com glow pulsante, CTA."""
    d.rectangle((0,0,W,H),fill=TINTA+(255,))
    # residual ribbons dissolve away at start
    da=1-e_out(seg(t,0.0,1.2))
    if da>0.02:
        rib,_=ribbon_layer(0,t+34,opacity=0.6*da)
        a=np.array(rib); a[...,3]=(a[...,3]*da).astype(np.uint8)
        base.alpha_composite(Image.fromarray(a),(0,int((1-da)*-120)))
    # light bloom behind logo
    pulse=0.5+0.5*math.sin(t*2*math.pi*0.55)
    vignette_light(base,W/2,760,620,0.10+0.05*pulse)
    la=e_back(seg(t,0.8,2.2))
    if la>0.02:
        lw=int(860*lerp(0.9,1.0,la))
        paste_logo(base,lw,W/2,700,t+40,white=True,glow_boost=1.15+0.35*pulse)
    # tagline
    ta=e_out(seg(t,2.0,2.9))
    d.text((W/2-spaced_w(d,"Design com identidade.",DMED(40))/2,905+(1-ta)*24),"Design com identidade.",font=DMED(40),fill=CREME+(int(230*ta),))
    # rule + sparkles ring
    ra=e_out(seg(t,2.4,3.2))
    rw=int(420*ra); d.rectangle((W/2-rw/2,1000,W/2+rw/2,1004),fill=FAISCA+(255,))
    for ang,rr_,sz,cc in [(0.4,330,18,FAISCA),(2.4,380,12,VIOLETA),(4.4,300,15,ROSA),(5.4,360,10,CREME)]:
        aa=(math.sin(t*1.8+ang*3)*0.5+0.5)*ra
        x=W/2+math.cos(ang+t*0.25)*rr_; y=700+math.sin(ang*1.7)*rr_*0.5
        draw_sparkle_d(d,x,y,sz*(0.6+0.5*aa),[FAISCA,VIOLETA,ROSA,CREME][ (ang and 0) ] if False else [FAISCA,VIOLETA,ROSA,CREME][int(ang)%4],aa)
    # CTA block
    ca=e_out(seg(t,3.4,4.4))
    if ca>0.02:
        y0=1180+(1-ca)*60
        d.text((MX,y0),"VAMOS CRIAR ALGO EXTRAORDINÁRIO",font=OF(52),fill=CREME+(int(255*ca),))
        d.text((MX,y0+72),"JUNTOS?",font=OF(52),fill=FAISCA+(int(255*ca),))
        # contact chips
        chips=[("WhatsApp  (17) 99144-2814",FAISCA),("@gambaro_studio",ROSA)]
        for i,(cp,col) in enumerate(chips):
            a2=e_out(seg(t,4.0+i*0.4,4.9+i*0.4))
            if a2>0.02:
                cw=spaced_w(d,cp,DB(28))+70
                rr(d,(MX,1370+i*96+(1-a2)*30,MX+cw,1370+i*96+64+(1-a2)*30),32,fill=col+(int(235*a2),))
                draw_sparkle_d(d,MX+34,1370+i*96+32+(1-a2)*30,10,(255,255,255),a2)
                d.text((MX+58,1370+i*96+16+(1-a2)*30),cp,font=DB(28),fill=(255,255,255,int(255*a2)))
    # entre em contato underline grow
    ea=e_out(seg(t,5.0,5.8))
    d.text((MX,1600+(1-ea)*16),"entre em contato",font=DMED(32),fill=CREME+(int(200*ea),))
    d.rectangle((MX,1656,MX+int(240*ea),1660),fill=CREME+(int(200*ea),))
    # tiny footer
    fa=e_out(seg(t,5.6,6.4))
    d.text((W/2-spaced_w(d,"seu negócio no ar em até 3 dias úteis.",DR(24))/2,1830),"seu negócio no ar em até 3 dias úteis.",font=DR(24),fill=CREME+(int(120*fa),))

# ---------------- master timeline ----------------
SC = [(0.0,5.0),(5.0,12.0),(12.0,25.0),(25.0,34.0),(34.0,43.0)]
SVC = [12.0,15.25,18.5,21.75]  # scene3 blocks (3.25s each)

def crossfade_frame(ti, render_fn_a, render_fn_b, k):
    """render two local-time frames and blend"""
    A=render_fn_a(ti[0]); B=render_fn_b(ti[1])
    return Image.blend(A.convert("RGB"),B.convert("RGB"),k).convert("RGBA")

def render_scene_full(si, lt):
    base=Image.new("RGBA",(W,H),CREME+(255,))
    d=ImageDraw.Draw(base)
    if si==0: scene01(lt,base,d)
    elif si==1: scene02(lt,base,d)
    elif si==2:
        idx=min(3,int(lt//3.25)); scene03(lt-idx*3.25,base,d,idx,lt)
    elif si==3: scene04(lt,base,d)
    else: scene05(lt,base,d)
    return base

def frame_at(f):
    t=f/FPS
    # find scene
    for si,(a,b) in enumerate(SC):
        if t< b or si==len(SC)-1:
            lt=t-a
            break
    XF=0.5  # crossfade duration
    end=SC[si][1]
    if si<len(SC)-1 and t> end-XF:
        k=e_io((t-(end-XF))/(XF))
        A=render_scene_full(si,min(lt,SC[si][1]-SC[si][0]))
        B=render_scene_full(si+1,k*0.001+0.001)
        return Image.blend(A.convert("RGB"),B.convert("RGB"),k)
    return render_scene_full(si,lt).convert("RGB")

def main():
    n0=int(sys.argv[1]) if len(sys.argv)>1 else 0
    n1=N if len(sys.argv)<3 else int(sys.argv[2])
    random.seed(7)
    for f in range(n0,n1):
        img=frame_at(f)
        img.save(f"{OUT}/f_{f:05d}.jpg",quality=92)
        if f%150==0: print("frame",f,flush=True)
    print("done",n0,n1)

if __name__=="__main__":
    main()
