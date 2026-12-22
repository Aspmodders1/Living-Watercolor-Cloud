"""Frame/sample-exact edit clock, built on the saved V19 rig.
V19 assets remain untouched; all transitions are confined to silent footage.
"""
from dataclasses import dataclass, asdict
from fractions import Fraction
import math
import numpy as np

RATE = 24000
LEAD = 1440  # 60 ms, same as V19's phoneme offset
TAIL = 960   # 40 ms silence after the last source sample
GUARD = 48   # 2 ms, outside the source samples
ACTIONS = {"walk","run","turn","sit","stand","cup","handshake","hug","face","speech"}

@dataclass(frozen=True)
class Shot:
    action: str
    first_frame: int
    frames: int
    transition: str
    transition_frames: int
    cue_start: int | None
    cue_end: int | None

def ceil_div(a,b):
    return -(-a//b)

def compile_plan(plan,fps,speech_samples):
    if fps not in (24,30,60):
        raise ValueError("Choose 24, 30 or 60 fps")
    if not isinstance(speech_samples,int) or speech_samples<=0:
        raise ValueError("Expected a positive verified source sample count")
    spf=RATE//fps
    rows=plan["shots"]
    if not 1<=len(rows)<=16 or sum(r["action"]=="speech" for r in rows)!=1:
        raise ValueError("V19 integration supports exactly one speech shot, at most 16 shots")
    shots=[]; cursor=0
    for row in rows:
        action=row["action"]
        seconds=Fraction(str(row["seconds"]))
        if action not in ACTIONS or not Fraction(1,4)<=seconds<=8:
            raise ValueError("Invalid shot action or duration")
        count=math.floor(seconds*fps+Fraction(1,2))
        start=end=None
        if action=="speech":
            minimum=ceil_div(LEAD+speech_samples+TAIL,spf)
            if count+1<minimum:
                raise ValueError("Speech shot too short to preserve cue and guard")
            count=max(count,minimum)
            if count>8*fps:
                raise ValueError("Speech exceeds V19 shot duration limit")
            start=cursor*spf+LEAD;end=start+speech_samples
        mode=row.get("transition","cut")
        if mode not in ("cut","paper-dissolve","pigment-dissolve"):
            raise ValueError("Unknown transition")
        n=0
        # The renderer has 60 ms lead-in for speech, insufficient for a dissolve.
        # Avoid exposing mouths over speech, or blending outgoing spoken shots.
        if mode in ("paper-dissolve","pigment-dissolve") and shots and action!="speech" and shots[-1].action!="speech":
            n=min(math.floor(Fraction(7,20)*fps) if mode=="pigment-dissolve" else math.floor(Fraction(1,4)*fps),count-2,shots[-1].frames-1)
            if n<3:n=0
        shots.append(Shot(action,cursor,count,mode if n else "cut",n,start,end))
        cursor+=count
    if cursor>60*fps:
        raise ValueError("Plan exceeds 60-second V19 limit")
    return shots

def normalized_plan(plan,shots,fps):
    return {"title":plan.get("title","V20 resume QA"),"shots":[
        {"action":s.action,"seconds":s.frames/fps,**({"outgoing_transition_frames":s.transition_frames} if s.transition=="pigment-dissolve" else {})} for s in shots]}

def render_audio(shots,fps,source):
    if source.dtype!=np.dtype("<i2") or source.ndim!=1:
        raise ValueError("Expected verified mono int16 PCM")
    spf=RATE//fps
    last=shots[-1];out=np.zeros((last.first_frame+last.frames)*spf,dtype="<i2")
    cue=next(s for s in shots if s.cue_start is not None)
    a,b=cue.cue_start,cue.cue_end
    if b-a!=len(source) or a<GUARD or b+GUARD>len(out):
        raise ValueError("Cue exceeds timeline or guards")
    out[a:b]=source
    # Match the boundary sample with a smooth 2-ms guard, without altering
    # a single verified phoneme sample or moving its sample clock.
    u=np.linspace(0.,1.,GUARD)
    w=u*u*(3-2*u)
    out[a-GUARD:a]=np.rint(w*int(source[0])).astype("<i2")
    out[b:b+GUARD]=np.rint(w[::-1]*int(source[-1])).astype("<i2")
    return out

def report(shots,fps,source,out):
    s=next(s for s in shots if s.cue_start is not None)
    a,b=s.cue_start,s.cue_end
    spf=RATE//fps
    frames=shots[-1].first_frame+shots[-1].frames
    checks={
       "length_exact":len(out)==frames*spf,
       "source_bit_exact":np.array_equal(out[a:b],source),
       "start_edge_continuous":int(out[a])-int(out[a-1])==0,
       "end_edge_continuous":int(out[b])-int(out[b-1])==0,
       "silence_outside_cue_guards":not np.any(out[:a-GUARD]) and not np.any(out[b+GUARD:]),
       "cue_within_shot":a==s.first_frame*spf+LEAD and b+TAIL<=(s.first_frame+s.frames)*spf,
       "no_dissolve_across_speech":all(not x.transition_frames or (i>0 and x.action!="speech" and shots[i-1].action!="speech") for i,x in enumerate(shots)),
    }
    if not all(checks.values()):
        raise ValueError(f"Audio/edit QA failure: {checks}")
    return {"fps":fps,"sample_rate":RATE,"frames":frames,"audio_samples":len(out),
            "cue_start_sample":a,"cue_end_sample":b,"checks":checks,
            "shots":[asdict(x) for x in shots]}

def paper_transition(previous,current,step,count):
    """Fade through paper; endpoints match their actual source frames exactly."""
    if count<3 or not 0<=step<count or previous.shape!=current.shape:
        raise ValueError("Invalid transition frame")
    if step==0:return previous.copy()
    if step==count-1:return current.copy()
    u=step/(count-1)
    paper=np.array([246,232,208],dtype=np.float32)
    alpha=(2*u if u<=.5 else 2*u-1)
    alpha=alpha*alpha*(3-2*alpha)
    a,b=(previous,paper) if u<=.5 else (paper,current)
    return np.rint(np.asarray(a,dtype=np.float32)*(1-alpha)+np.asarray(b,dtype=np.float32)*alpha).clip(0,255).astype(np.uint8)

def pigment_transition(previous,current,step,count):
    """Moving two-shot pigment reveal. No blank paper flash, no frame interpolation.
    A deterministic feathered field travels over the image; source endpoints are exact.
    """
    if count<3 or not 0<=step<count or previous.shape!=current.shape or previous.ndim!=3 or previous.shape[-1]!=3:
        raise ValueError("Invalid pigment transition frame")
    if step==0:return previous.copy()
    if step==count-1:return current.copy()
    h,w,_=previous.shape
    y,x=np.ogrid[0:1:complex(h),0:1:complex(w)]
    field=.72*x+.28*y+.055*np.sin(21*x+13*y)+.025*np.sin(51*x-39*y)
    field=(field-field.min())/max(1e-8,field.max()-field.min())
    u=step/(count-1);u=u*u*(3-2*u)
    feather=.11
    center=(1+2*feather)*u-feather
    a=np.clip((center-field+feather)/(2*feather),0,1)
    a=(a*a*(3-2*a))[:,:,None]
    # Mix in approximately linear light to avoid a murky seam.
    old=(previous.astype(np.float32)/255.)**2.2
    new=(current.astype(np.float32)/255.)**2.2
    return np.rint(255*np.clip(old*(1-a)+new*a,0,1)**(1/2.2)).astype(np.uint8)
