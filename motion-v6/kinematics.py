"""Deterministic screen-plane skeleton and contact geometry for original watercolor actors.
Distances are in the 720x1280 stage, never in output pixels.
"""
from __future__ import annotations
import math
from motion import clamp, ease, ik, lerp, rotate
from catalog import AGES, BUILDS

def smooth(t,a,b):return ease((t-a)/max(1e-9,b-a))
def blend(a,b,w):return a+(b-a)*clamp(w)
def world(s,q):
    x,y,z=s['root'];return (x+s['facing']*q[0]*z,y+(q[1]-360)*z)
def local(s,q):
    x,y,z=s['root'];return ((q[0]-x)/(z*s['facing']),(q[1]-y)/z+360)
def dimensions(p):
    _,hx,hy,hip,torso,leg,shoulders=AGES[p['age']];width,waist,limb=BUILDS[p['build']]
    return dict(hx=hx,hy=hy,hip=hip*width,torso=torso,leg=leg,shoulders=shoulders*width,width=width,waist=waist,limb=limb)
def geometry(p,s):
    d=dimensions(p);leg=d['leg'];l1,l2=64*leg,61*leg
    hy0=348-124*leg
    pelvis=s['pelvis'];hip_x=s.get('hip_shift',0.)
    for side,v in s['legs'].items():
        dx=v['target'][0]-(side*19*d['hip']+hip_x)
        # Reduce extension near singularity, preserving planted contact.
        ry=math.sqrt(max(.01,(l1+l2-.5)**2-dx*dx))
        pelvis=max(pelvis,v['target'][1]-hy0-ry)
    hy0+=pelvis+s.get('pose_drop',0.)
    legs={}
    for side,v in s['legs'].items():
        h=(side*19*d['hip']+hip_x,hy0);bend=s.get('knee_bend',{}).get(side,-side)
        k,a=ik(h,v['target'],l1,l2,bend)
        legs[side]={**v,'hip':h,'knee':k,'ankle':a,'reach_error':math.dist(v['target'],a)*s['root'][2],'l1':l1,'l2':l2}
    return {**d,'legs':legs,'hip_y':hy0,'hip_x':hip_x}
def body_local(p,s,g,q):
    px,py=q;u=clamp((224-py)/120)
    # Yaw is a bounded 2.5D projection, not a surface rotating through the back.
    yaw=s.get('body_width',1.)
    return (px*yaw+g['hip_x']+(s['torso_lean']+(4 if p['age']=='elder' else 0))*u,
            g['hip_y']+(py-224)*g['torso']+s['breath']*u)
def body_point(p,s,g,q):return world(s,body_local(p,s,g,q))
def head_point(p,s,g,q):
    px,py=q;dy=s['jaw']*clamp((py-67)/34)
    px*=g['hx']*(1+.011*dy)*s.get('head_width',1.)/s.get('body_width',1.)
    py=102+(py+dy-102)*g['hy']
    px,py=rotate((px,py),(0,102),s['head_tilt']+(.025 if p['age']=='elder' else 0))
    px+=s.get('head_shift',0.)/s.get('body_width',1.)
    return body_point(p,s,g,(px,py))
def head_disc(p,s,g=None):
    g=g or geometry(p,s)
    # Conservative axis-aligned enclosing ellipse for the painted head.
    c=head_point(p,s,g,(0,50));z=s['root'][2]
    return c,(52*g['hx']*s.get('head_width',1.)*z,57*g['hy']*g['torso']*z)
def torso_disc(p,s,g=None):
    g=g or geometry(p,s);c=body_point(p,s,g,(0,171));z=s['root'][2]
    return c,(46*g['shoulders']*s.get('body_width',1.)*z,65*g['torso']*z)
def ellipse_gap(a,b):
    """Signed separation on center axis of two enclosing axis-aligned ellipses."""
    ca,ra=a;cb,rb=b;dx,dy=cb[0]-ca[0],cb[1]-ca[1];d=math.hypot(dx,dy)
    ux,uy=(dx/d,dy/d) if d>1e-9 else (1.,0.)
    # Radial support projected onto the center direction (conservative).
    return d-math.hypot(ra[0]*ux,ra[1]*uy)-math.hypot(rb[0]*ux,rb[1]*uy)
def point_inside_ellipse(point,ellipse,inset=0):
    (x,y),(rx,ry)=ellipse
    return ((point[0]-x)/max(1,rx-inset))**2+((point[1]-y)/max(1,ry-inset))**2<1
def segment_penetration(a,b,ellipse,margin=0):
    """Sample contact proxy at many fixed positions; returns count inside."""
    return sum(point_inside_ellipse(lerp(a,b,i/16),ellipse,-margin) for i in range(1,16))
def arm_lengths(p,s):
    d=dimensions(p);z=s['root'][2]
    factor=(.55+.45*d['torso'])*z
    return 43*factor,42*factor
def neutral_target(p,s,side,holding=False):
    g=geometry(p,s);sh=g['shoulders'];sw=s['wind']+s['swing']*6
    if side==-1 and holding:return (-70*sh+sw*.16,157+s['breath']*.5)
    swing=-side*s['swing']*21;ges=s['gesture'] if side==1 else (0,0)
    return (side*47*sh+swing+ges[0],213-abs(swing)*.26+ges[1])
def shoulder_point(p,s,side,g=None):
    g=g or geometry(p,s);return body_point(p,s,g,(side*41*g['shoulders'],140))
def arm_geometry(p,s,side,holding=False):
    g=geometry(p,s);shoulder=shoulder_point(p,s,side,g)
    target=s.get('world_arms',{}).get(side)
    if target is None:target=body_point(p,s,g,s.get('arm_targets',{}).get(side,neutral_target(p,s,side,holding)))
    l1,l2=arm_lengths(p,s);head=head_disc(p,s,g)
    forced=s.get('arm_bend',{}).get(side);options=[]
    for bend in (-1,1):
        e,w=ik(shoulder,target,l1,l2,bend)
        penalty=segment_penetration(shoulder,e,head,3)+segment_penetration(e,w,head,3)
        if forced is not None:penalty+=0 if bend==forced else 100
        else:penalty+=0 if bend==side*s['facing'] else .12
        # Avoid a raised elbow in an embrace unless commanded.
        if s.get('action')=='hug':penalty+=max(0,shoulder[1]-e[1])*.035
        options.append((penalty,e,w,bend))
    penalty,e,w,bend=min(options,key=lambda a:a[0])
    return dict(shoulder=shoulder,elbow=e,wrist=w,target=target,l1=l1,l2=l2,bend=bend,reach_error=math.dist(w,target),
                head_hits=segment_penetration(shoulder,e,head)+segment_penetration(e,w,head))
def finger_geometry(s,arm,side,limb,grip=None):
    """Four fingers and thumb, each two/three rigid segments with a continuous curl.
    Relative to the wrist; no independent jitter or discontinuous finger angles.
    """
    w=arm['wrist'];e=arm['elbow'];angle=math.atan2(w[1]-e[1],w[0]-e[0])
    z=s['root'][2];k=z*limb
    grip=clamp(s.get('grip',{}).get(side,.15) if grip is None else grip)
    spread=clamp(s.get('finger_spread',{}).get(side,.25))
    # Palm direction is the forearm axis; a grip curves towards the thumb.
    d=(math.cos(angle),math.sin(angle));n=(-d[1],d[0]);p=(w[0]+2.2*k*d[0],w[1]+2.2*k*d[1])
    fingers=[]
    for i,length in enumerate((8.1,9.6,9.1,7.4)):
        offset=(i-1.5)*3.2*k
        start=(p[0]+d[0]*4.4*k+n[0]*offset,p[1]+d[1]*4.4*k+n[1]*offset)
        a=angle+(i-1.5)*.13*spread
        points=[start]
        for j,fraction in enumerate((.46,.32,.22)):
            theta=a+(j+1)*grip*.59*(-1 if side==-1 else 1)
            last=points[-1];points.append((last[0]+math.cos(theta)*length*k*fraction,last[1]+math.sin(theta)*length*k*fraction))
        fingers.append(points)
    thumb=[(p[0]-n[0]*5*k,p[1]-n[1]*5*k)]
    for j,length in enumerate((5.0,3.8)):
        theta=angle-1.01+grip*(.6+j*.5)
        last=thumb[-1];thumb.append((last[0]+math.cos(theta)*length*k,last[1]+math.sin(theta)*length*k))
    return dict(palm=p,fingers=fingers,thumb=thumb,scale=k,angle=angle,grip=grip)
def support(s,p,g=None):
    g=g or geometry(p,s);feet=[world(s,v['ankle']) for v in g['legs'].values() if v['planted']]
    hip=world(s,(g['hip_x'],g['hip_y']));chest=body_point(p,s,g,(0,150))
    head=head_disc(p,s,g)[0];com=(hip[0]*.56+chest[0]*.30+head[0]*.14,hip[1]*.56+chest[1]*.30+head[1]*.14)
    margin=12*s['root'][2]
    span=(min(x[0] for x in feet)-margin,max(x[0] for x in feet)+margin) if feet else None
    # Balance is a projected proxy. Dynamic motion may legitimately move outside static support.
    gap=max(0,span[0]-com[0],com[0]-span[1]) if span else 0.
    return dict(feet=feet,com=com,span=span,outside=gap)

def segment_clearance(a,b,ellipse,margin=0.):
    """Continuous normalized closest approach to an elliptical obstacle."""
    (cx,cy),(rx,ry)=ellipse;rx=max(1,rx+margin);ry=max(1,ry+margin)
    ax,ay=(a[0]-cx)/rx,(a[1]-cy)/ry;bx,by=(b[0]-cx)/rx,(b[1]-cy)/ry
    dx,dy=bx-ax,by-ay;den=dx*dx+dy*dy
    u=clamp(-(ax*dx+ay*dy)/den) if den>1e-12 else 0.
    return math.hypot(ax+u*dx,ay+u*dy)
