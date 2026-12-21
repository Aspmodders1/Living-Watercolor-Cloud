"""Original, royalty-free procedural film score and scene foley (24 kHz stereo)."""
import math
import numpy as np
from scipy.ndimage import gaussian_filter1d
SR=24000
def tone(t,f,phase=0):return np.sin(2*np.pi*f*t+phase)
def midi(n):return 440*2**((n-69)/12)
def score(total,cues,voice):
    rng=np.random.default_rng(29841);N=round(total*SR);music=np.zeros((N,2),np.float32);fx=np.zeros_like(music)
    def add(buf,at,x,pan=0,level=1.):
        i=max(0,round(at*SR));j=min(N,i+len(x))
        if j<=i:return
        p=(pan+1)*np.pi/4
        buf[i:j,0]+=x[:j-i]*level*np.cos(p);buf[i:j,1]+=x[:j-i]*level*np.sin(p)
    def pad(at,n,d,amp,pan):
        t=np.arange(round(d*SR))/SR;env=np.minimum(t/.85,1)*np.minimum((d-t)/.8,1);env=np.maximum(env,0)
        f=midi(n);wave=.62*tone(t,f)+.15*tone(t,f*2.003,.3)+.14*tone(t,f*.998,1.1)+.08*tone(t,f*3.002)
        add(music,at,wave*env*(.86+.14*tone(t,.22)),pan,amp)
    def pluck(at,n,amp,pan,decay=.92):
        d=2.6;t=np.arange(round(d*SR))/SR;f=midi(n)
        env=(1-np.exp(-t*45))*np.exp(-t/decay)
        w=tone(t,f)+.29*tone(t,2*f+.3,.3)+.11*tone(t,3*f-.4)
        add(music,at,w*env,pan,amp)
        add(music,at+.14,w*env,-pan,amp*.19)
    def soft_boom(at,amp=.08,f=57):
        t=np.arange(round(1.8*SR))/SR;w=np.sin(2*np.pi*(f*t-10*(1-np.exp(-2*t))))*np.exp(-t*5)*(1-np.exp(-t*45))
        add(fx,at,w,0,amp)
    def knock(at):
        t=np.arange(round(.31*SR))/SR
        noise=gaussian_filter1d(rng.standard_normal(len(t)),3)
        x=(.5*tone(t,126)+.27*tone(t,190)+.23*noise)*np.exp(-t*20)*(1-np.exp(-t*100))
        add(fx,at,x,.25,.13)
    # First instant: muted mystery hit; after hook a warm D-minor memory.
    soft_boom(.015,.07,64)
    warm_start=cues[1]['start'];tension_start=cues[3]['start']
    chords=[[50,57,62,65],[46,53,58,62],[53,60,65,69],[48,55,60,64]]
    for j,at in enumerate(np.arange(warm_start,tension_start,3.2)):
        ch=chords[j%4];d=min(3.95,tension_start-at+.35)
        for k,n in enumerate(ch):pad(float(at),n,d,.023 if k<2 else .017,(-.45+.30*k))
        for k,n in enumerate([ch[1]+12,ch[2]+12,ch[3]+12,ch[2]+12]):
            p=float(at)+.23+k*.56
            if p<tension_start:pluck(p,n,.043 if k==0 else .024,(-1)**k*.38)
    # Suspense: low sustained and evolving minor-second accents, no ticking
    # during the dialogue. Interleave the original musical memory motif.
    for j,at in enumerate(np.arange(tension_start,total,3.6)):
        d=min(4.35,total-at+.4);root=[38,36,41,37][j%4]
        pad(float(at),root,d,.038,-.35);pad(float(at),root+12,d,.019,.45)
        pad(float(at),root+19,d,.018,-.12)
        if j%2==1:pad(float(at),root+25,d,.012,.42)
    for j,at in enumerate(np.arange(tension_start+.55,total-1.4,2.55)):
        pluck(float(at),[69,65,67,62,70,65][j%6],.035,(-1)**j*.43,.8)
    # Door foley as scene cues, with no incessant loud ticks.
    door=cues[3]['start'];knock(max(0,door-.17));knock(door+.10)
    knock(cues[3]['end']+.19)
    soft_boom(cues[4]['start']-.08,.065,51)
    soft_boom(cues[6]['start']-.09,.058,49)
    final=cues[-1];soft_boom(max(0,final['end']-.18),.11,46)
    # Soft room-tone wind and tapered suspense swell.
    t=np.arange(N)/SR
    wind=gaussian_filter1d(rng.standard_normal(N).astype(np.float32),20)
    wind=wind/(np.std(wind)+1e-7)
    late=np.clip((t-tension_start)/1.5,0,1)
    fx[:,0]+=wind*.0028*late;fx[:,1]+=np.roll(wind,29)*.0026*late
    # Keep the score audible beneath speech without masking consonants.
    active=gaussian_filter1d(np.clip(np.abs(voice)*7,0,1),SR*.045)
    duck=1-.42*np.clip(active*1.9,0,1)
    music*=duck[:,None]
    # Fade gently, then sharply fall away at the final reveal.
    fade=np.clip((total-t)/.34,0,1);music*=fade[:,None];fx*=fade[:,None]
    return music,fx
