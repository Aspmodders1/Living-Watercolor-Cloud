"""Original, deterministic continuous acting controls. No voice modification."""
import math

# smile, sadness, brow lift, cheek, fear
EMOTIONS={
 'calm':(0.,0.,.04,.04,0.),
 'curious':(.05,.05,.40,.08,.12),
 'worried':(0.,.43,.48,.06,.30),
 'surprised':(0.,.05,.76,.03,.58),
 'relieved':(.63,0.,.29,.48,.04),
 'sad':(0.,.65,.15,.05,.13),
}

def curve(keys,u):
    """C2 quintic interpolation, including matching slopes at key boundaries."""
    if not math.isfinite(u):raise ValueError('nonfinite acting time')
    u=max(0.,min(1.,float(u)))
    for (a,p),(b,q) in zip(keys,keys[1:]):
        if u<=b:
            x=max(0.,min(1.,(u-a)/(b-a)))
            x=x*x*x*(10+x*(-15+6*x))
            return tuple((1-x)*i+x*j for i,j in zip(p,q))
    return tuple(keys[-1][1])

def reaction(t,d):
    if d<=0:raise ValueError('acting duration must be positive')
    u=t/d
    e=curve([(0.,EMOTIONS['calm']),(.25,EMOTIONS['worried']),(.49,EMOTIONS['surprised']),(.73,EMOTIONS['relieved']),(1.,EMOTIONS['sad'])],u)
    # Silent reaction: a single small surprised inhale, not repetitive fake speech.
    mouth=curve([(0.,(0.,0.,0.)),(.25,(.04,0.,0.)),(.49,(.20,.19,.05)),(.73,(.015,0.,0.)),(1.,(0.,0.,0.))],u)
    gaze=curve([(0.,(0.,0.)),(.25,(-.005,-.001)),(.49,(.004,.002)),(.73,(.002,0.)),(1.,(-.004,-.003))],u)
    return e,mouth,gaze

def speech_act(t,d):
    if d<=0:raise ValueError('acting duration must be positive')
    u=t/d
    # Cached cue asks who is there so late; tension rises and holds.
    e=curve([(0.,EMOTIONS['curious']),(.35,EMOTIONS['worried']),(.72,(0.,.30,.62,.05,.46)),(1.,EMOTIONS['worried'])],u)
    gaze=curve([(0.,(-.005,.001)),(.23,(-.005,.001)),(.38,(.002,.002)),(.65,(.002,.002)),(.85,(-.004,0.)),(1.,(-.004,0.))],u)
    return e,gaze

def secondary_motion(action,t):
    # Bounded, zero-centred cloth/hair follow-through, not a cloth simulation.
    hz,amp={'walk':(1/1.18,.75),'run':(1/.77,1.),'turn':(.72,.45),'hug':(.45,.28),'handshake':(.5,.25)}.get(action,(.4,.10))
    return amp*math.sin(2*math.pi*hz*t),amp*math.sin(2*math.pi*hz*t-1.05)
