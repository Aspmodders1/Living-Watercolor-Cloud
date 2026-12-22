"""Frame-rate independent eye fixation, brow asymmetry and blink beats.
No audio/phoneme control; these tracks layer on the verified V21 acting."""
import math
from acting_v21 import curve

def performance(action,t,d,speech_blinks=None):
    if d<=0 or not math.isfinite(t):raise ValueError("invalid performance time")
    u=max(0.,min(1.,t/d))
    if action=='speech':
        # A wary look off-axis, one deliberate refixation, then a held stare.
        gaze=curve([(0.,(-.005,.001)),(.25,(-.005,.001)),(.34,(.001,.0015)),(.66,(.001,.0015)),(.76,(-.0035,.0005)),(1.,(-.0035,.0005))],u)
        brow=curve([(0.,(.08,.20)),(.26,(.35,.46)),(.57,(.18,.36)),(.85,(-.08,.28)),(1.,(.04,.20))],u)
        centers=tuple(c/d for c in speech_blinks) if speech_blinks is not None else (.10,.49)
    elif action=='face':
        gaze=curve([(0.,(0.,0.)),(.20,(-.004,-.001)),(.32,(-.004,-.001)),(.43,(.004,.0015)),(.63,(.004,.0015)),(.76,(-.001,-.002)),(1.,(-.003,-.0025))],u)
        brow=curve([(0.,(0.,.02)),(.27,(.32,.48)),(.49,(.08,.62)),(.71,(-.22,.12)),(1.,(.08,.48))],u)
        centers=(.22,.76)
    else:return (0.,0.),(0.,0.),0.
    # Fast closing, gently slower reopening; zero slope at all boundaries.
    blink=0.
    for c in centers:
        dt=t-c*d
        if -.055<=dt<=.09:
            w=curve([(0.,(0.,)),(.055/.145,(1.,)),(1.,(0.,))],(dt+.055)/.145)[0]
            blink=max(blink,w)
    return gaze,brow,blink
