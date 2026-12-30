"""Travel swatches. Frame indices refer to the original 30 fps clock."""
from bisect import bisect_right
from functools import lru_cache
from math import floor
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

TICKS = (0,117,235,263,294,324,379,408,467,524,581,640,698,734,764,814,850)
HUES = (185,255,103,2,56,173,56,274,183,186,52,107,179,359,204,47)
DEFAULT = ("15  PM|海岸","18  PM|林间","Forest  green","Crimson","Beige","远行","Moss  yellow","まっている",
           "Sky  blue","Deep  blue","Warm  light","Silver  gray","Ice  blue","Cherry  red","Snow  blue","Prairie  yellow")
# Normalized focal points on source images for the split-screen framing.
FOCUS={2:(.5,.6),3:(.32,.5),4:(.447,.5),5:(.5,.625),6:(.5,.605),15:(.567,.5)}
_last = None

def palette(im, i):
    rgb=np.asarray(im.resize((64,64),Image.Resampling.LANCZOS),dtype=float).reshape(-1,3)
    lo=rgb.min(1)
    hi=rgb.max(1)
    mid=(lo+hi)*.5
    delta=hi-lo
    r,g,b=rgb.T
    h=np.where(hi==r,g-b,np.where(hi==g,2*delta+b-r,4*delta+r-g))
    hue=(h*60/np.maximum(1,delta))%360
    diff=abs(hue-HUES[i])
    score=(1-delta/256 if i==11 else (.15+delta/160)*np.exp(-np.minimum(diff,360-diff)/50))*(1-abs(mid-142)/278)
    valid=(mid>=12)&(mid<=248)
    bins=(rgb.astype(int)>>5) @ np.array([64,8,1])
    counts=np.bincount(bins[valid],minlength=512)
    if valid.any():
        ranks=np.bincount(bins[valid],score[valid],minlength=512)/np.sqrt(np.maximum(counts,1))
        chosen=rgb[(bins==np.argmax(ranks))&valid].mean(axis=0)
    else:
        chosen=np.array([100.,120.,130.])
    chosen=np.floor(chosen+.5)
    color=np.floor(np.clip((chosen-chosen.mean())*1.12+chosen.mean()*.82+44,3,252)+.5)
    fg='#39444d' if color @ np.array([.299,.587,.114])>168 else ('#ffdf91' if i in (3,13) else '#fffdf7')
    return tuple(int(t) for t in color),fg

@lru_cache(maxsize=12)
def _font(path, size):
    return ImageFont.truetype(str(path), size)

def _text(im,word,y,size,fg,path):
    if not word.strip():
        return
    font=_font(path,size*2)
    x0,y0,x1,y1=font.getbbox(word)
    if x1<=x0 or y1<=y0:
        return
    ink=Image.new("L",(x1-x0,y1-y0),0)
    ImageDraw.Draw(ink).text((-x0,-y0),word,font=font,fill=255)
    scale=min(.5,635/(ink.width*.81))
    ink=ink.resize((max(1,round(ink.width*.81*scale)),max(1,round(ink.height*scale))),Image.Resampling.LANCZOS)
    x,y=1200-ink.width//2,round(y-ink.height/2)
    im.paste(fg,(x,y,x+ink.width,y+ink.height),ink)

def render(f, images, cfg, assets):
    global _last
    i=max(0,bisect_right(TICKS,f)-1)
    im=images[i%len(images)]
    words=cfg.get("words") or []
    word=str(words[i] if i<len(words) else DEFAULT[i] if i<16 else "").replace("林間","林间")
    key=i,word,assets
    if _last is not None and _last[0] is im and _last[1]==key:
        return _last[2].copy()
    u,v=im.size;ax,ay=FOCUS.get(i,(.5,.5))
    c=min(u,v);l=max(0,min(u-c,u*ax-c/2));t=max(0,min(v-c,v*ay-c/2))
    src=im.resize((800,800),Image.Resampling.LANCZOS,(l,t,l+c,t+c))
    if i==16:
        out=Image.new('RGB',(1600,800),'black')
        out.paste(Image.blend(src,Image.new("RGB",src.size,(5,12,12)),146/255),(400,0))
    else:
        bg,fg=palette(src,i)
        out=Image.new("RGB",(1600,800),bg)
        out.paste(src,(0,0))
        rows=word.split('|')
        for j,row in enumerate(rows):
            size=46 if len(rows)==1 else 49 if j==0 else 42
            _text(out,row,400+(j-(len(rows)-1)/2)*min(87,650/len(rows)),size,fg,assets/'font.ttf')
    _last=im,key,out
    return out.copy()
