"""Pure deterministic pose choreography and two-bone limb solving."""
import math
from math import sin,cos,pi,sqrt,atan2
def clamp(x,a=0,b=1): return max(a,min(b,x))
def smooth(x): x=clamp(x); return x*x*(3-2*x)
def key(u,points):
    for (a,x),(b,y) in zip(points,points[1:]):
        if u<=b:return x+(y-x)*smooth((u-a)/(b-a))
    return points[-1][1]
def ik(a,b,l1,l2,bend=1):
    dx=b[0]-a[0]; dz=b[1]-a[1]; d=math.hypot(dx,dz)
    if d<1e-7: dx,dz,d=0,-1,1
    ux,uz=dx/d,dz/d;d=clamp(d,abs(l1-l2)+.001,l1+l2-.001)
    along=(l1*l1-l2*l2+d*d)/(2*d);off=sqrt(max(0,l1*l1-along*along))*bend
    knee=(a[0]+ux*along-uz*off,a[1]+uz*along+ux*off)
    target=(a[0]+ux*d,a[1]+uz*d)
    return knee,target
def angle(a,b):return atan2(-(b[0]-a[0]),-(b[1]-a[1]))
EMOTION={"wait":"neutral","walk":"worried","reach":"worried","sad":"sad","comfort":"warm","guard":"determined","dash":"determined","strike":"angry","dodge":"surprised","recover":"worried","hope":"happy","run":"determined","jump":"surprised","block":"determined","kneel":"sad","stumble":"surprised"}
EMOTIONS=set(EMOTION.values())|{"relieved"}
def choreography(action,t,u,side,duration):
    """Coordinates are body-local; root and foot targets share a stable ground plane."""
    d=-side;u=clamp(u);move=0.;lift=0.;crouch=0.;lean=0.;hands={-1:(-.39,1.39),1:(.39,1.39)};feet={-1:(-.17,.13),1:(.17,.13)}
    breathing=.012*sin(2*pi*.7*t);twist=0
    if action in ("walk","run","dash"):
        travel=min(.58,duration*(.36 if action=="walk" else .78));move=d*travel*(smooth(u) if action=="dash" else u)
        # One/two strides; stance foot stays at a constant world x until swing.
        cycles=max(1,round(duration*(1.15 if action=="walk" else 1.7)))
        for s in (-1,1):
            phase=u*cycles+(.5 if s==1 else 0);cycle=math.floor(phase);f=phase-cycle;step=travel/cycles
            anchor=d*step*(cycle-.25);x=anchor
            z=.13
            if f>.56:
                q=(f-.56)/.44;x=anchor+d*step*smooth(q);z+=.24*sin(pi*q)
            feet[s]=(s*.16+x-move,z)
            hands[s]=(s*.38+d*.24*sin(2*pi*phase),1.47+.12*cos(2*pi*phase))
        crouch=.035*abs(sin(2*pi*u*cycles));lean=d*(.12 if action!="walk" else .05)
    elif action=="jump":
        lift=.70*4*u*(1-u);crouch=.16*(1-smooth(u/.15))+ .14*smooth((u-.82)/.18)
        for s in (-1,1):
            feet[s]=(s*.21,.13+.22*sin(pi*u));hands[s]=(s*.56,1.90+.20*sin(pi*u))
        move=d*.40*smooth(u);lean=d*.13
    elif action in ("strike","guard","block","dodge","stumble","recover"):
        if action=="strike":
            swing=key(u,[(0,0),(.22,-.25),(.38,-.35),(.55,1),(.63,1),(.82,.28),(1,0)])
            reach=key(u,[(0,.10),(.30,-.20),(.56,.76),(.64,.76),(1,.12)])
            move=d*key(u,[(0,0),(.28,-.12),(.56,.30),(.70,.30),(1,0)]);lean=d*.22*swing
            hands[d]=(d*(.40+reach),1.98+.13*swing);hands[-d]=(-d*.29,1.79)
            crouch=.08+.10*max(0,-swing);twist=.12*swing
        elif action in ("guard","block"):
            hands[d]=(d*.31,2.11);hands[-d]=(-d*.14,1.96);crouch=.13;lean=d*.08
        elif action in ("dodge","stumble"):
            v=key(u,[(0,0),(.25,.10),(.55,1),(.78,.8),(1,.12)])
            move=-d*.30*v;crouch=.31*v;lean=-d*.36*v
            hands[d]=(d*.50,1.72+.19*v);hands[-d]=(-d*.63,1.65)
        else:
            v=sin(pi*u);crouch=.14*(1-u);hands[d]=(d*.41,1.48+.22*v)
        feet={-1:(-.29-move*.35,.13),1:(.29-move*.35,.13)}
    elif action in ("reach","comfort","hope","sad","kneel"):
        q=smooth(u/.45)
        if action in ("reach","comfort"):
            hands[d]=(d*(.39+.51*q),1.52+.32*q);hands[-d]=(-d*.37,1.40);move=d*.22*q;lean=d*.07*q
        elif action=="hope":hands[d]=(d*.35,1.57+.27*q);hands[-d]=(-d*.38,1.48)
        else:
            lean=d*.06;crouch=.085*q if action=="sad" else .43*q
            hands={-1:(-.24,1.38-.14*q),1:(.25,1.37-.14*q)}
    return {"move":move,"lift":lift,"crouch":crouch,"lean":lean,"hands":hands,"feet":feet,"breathing":breathing,"twist":twist}
