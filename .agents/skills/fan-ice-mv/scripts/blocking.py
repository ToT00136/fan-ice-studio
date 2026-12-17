"""Reusable blocking helpers in beats. 3D positions use a Y-up right handed world."""
from functools import lru_cache
from pathlib import Path
import numpy as np
import cv2 as cv
import skia as sk
from scipy.interpolate import PchipInterpolator
def ease(a,b,x):
    if a==b:return float(x>=b)
    t=min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3.-2.*t)
def axis(keys):
    p=np.array(keys,float)
    if p.ndim!=2 or len(p)<2 or np.any(np.diff(p[:,0])<=0):raise ValueError("Beats must strictly increase")
    f=PchipInterpolator(p[:,0],p[:,1:],axis=0)
    return lambda b:f(np.clip(b,p[0,0],p[-1,0]))
def pose(b,prepare,contact,release,hold=0.):
    """Timed anticipation, strike, hold and release. Return displacement in [−0.1,1]."""
    if not prepare<contact<=contact+hold<release:raise ValueError("Invalid action times")
    return axis([(prepare,0.),(prepare+(contact-prepare)*.21,-.097),(contact,1.)]+([(contact+hold,1.)]if hold else [])+[(release,0.)])(b)[0]
def project(vp,pts,width=1080,height=1080):
    p=np.array(pts,dtype=float).reshape(-1,3)
    clip=np.column_stack((p,np.ones(len(p))))@np.array(vp).T
    if np.min(clip[:,3])<=1.e-5:return None
    uv=clip[:,:2]/clip[:,3:4]
    return ((uv*[1,-1]+1.)*[width*.5,height*.5]).astype('f4')
def mount(canvas,vp,quad,source_size=(1080,1080),view_size=(1080,1080)):
    """Prepend homography to a saved canvas. quad is upper-left, upper-right, lower-right, lower-left."""
    target=project(vp,quad,*view_size)
    if target is None or len(target)!=4 or abs(cv.contourArea(target))<2.:return False
    w,h=source_size
    H=cv.getPerspectiveTransform(np.float32([[0,0],[w,0],[w,h],[0,h]]),target)
    canvas.concat(sk.Matrix.MakeAll(*H.ravel().tolist()))
    return True
@lru_cache(24)
def typeface(name):
    f=sk.Typeface.MakeFromFile(str(Path(name)))
    if not f:raise ValueError("Cannot load font "+str(name))
    return f
def lettering(canvas,word,at,width,size,font,fill,enter=1.,kerning=.045,edge=0xff151624,relief=.04,arc=0.,lift=.3):
    """Baseline bent by arc (degrees). Designed for single-line Latin or CJK graphics."""
    t=typeface(font)
    f=sk.Font(t,128);f.setSubpixel(True)
    advances=[f.measureText(ch)+kerning*128 for ch in word]
    run=max(1.,sum(advances)-kerning*128)
    cursor=0.
    for j,(ch,d) in enumerate(zip(word,advances)):
        a=.78*j/max(1,len(word)-1)
        q=ease(a,a+.22,enter)
        x=((cursor+.5*(d-kerning*128))/run-.5)
        cursor+=d
        if q<=.00001 or ch==' ':continue
        canvas.save()
        canvas.translate(*at)
        if arc:
            radius=width/np.deg2rad(arc)
            canvas.translate(0.,radius);canvas.rotate(x*arc);canvas.translate(0.,-radius)
        else:canvas.translate(x*width,0.)
        canvas.translate(0.,(1.-q)*size*lift)
        canvas.scale(width/run,(.4+q*.6)*size/128)
        box=sk.Rect();f.measureText(ch,bounds=box)
        for h,color,thickness in [(128*relief,edge,3.4),(0,edge,1.25),(0,fill,0)]:
            if thickness and not edge:continue
            brush=sk.Paint(AntiAlias=True,Color=color)
            if thickness:
                brush.setStyle(sk.Paint.kStroke_Style);brush.setStrokeWidth(thickness);brush.setStrokeJoin(sk.Paint.kRound_Join)
            canvas.drawString(ch,-.5*(box.left()+box.right()),h-.5*(box.top()+box.bottom()),f,brush)
        canvas.restore()

