"""Offline original procedural SFX, score and speech-first mix.
All cue onsets authored or derived from V6 contact clocks, never metronomic.
No network/API and no voice synthesis here.
"""
import hashlib, math,numpy as np
from scipy.signal import butter,sosfilt
from pipeline import RATE
from quality import wav_save
from motion import ease
def rng_for(*keys):
    seed=int.from_bytes(hashlib.sha256(':'.join(map(str,keys)).encode()).digest()[:8],'big')
    return np.random.default_rng(seed)
def step_end(gait,end):
    lo,hi=0.,gait.end
    for _ in range(42):
        mid=(lo+hi)/2
        if gait.root(mid)[1]<end:lo=mid
        else:hi=mid
    return hi if end<1 else gait.end
def event_plan(sc,d):
    events=[]
    def add(kind,t,actor,source):
        n=round(t*RATE)
        if 0<=n<round(sc['duration']*RATE):events.append({'kind':kind,'scene':sc['id'],'actor':actor,'sample':n,'seconds':round(n/RATE,6),'source':source})
    def gait_events(g,actor,offset=0.,source='gait'):
        for side,items in g.events.items():
            for _,end,_ in items:add('footstep',offset+step_end(g,end),actor,f'{source}:{side}')
    for cid,g in d.gaits.items():gait_events(g,cid)
    for h in d.hugs:
        for cid in h.ids:
            gait_events(h.paths[cid],cid,h.start,'hug-approach')
            gait_events(h.return_paths[cid],cid,h.end-h.leave,'hug-release')
        add('cloth',h.start+.37*h.span,'+'.join(h.ids),'hug-contact')
    for a in sc['cast']:
        for q in a.get('actions',[]):
            if q['kind']=='jump':add('landing',q['from']+.78*(q['to']-q['from']),a['character'],'jump-land-phase')
            elif q['kind']=='sit':add('cloth',q['from']+min(1.05,(q['to']-q['from'])*.45),a['character'],'seat-contact')
    if sc.get('studio_prop'):
        p=sc['studio_prop']
        for k in ('pickup','release'):add('lantern-'+k,p[k],p['owner'],'prop-contact')
    return sorted(events,key=lambda e:(e['sample'],e['actor'],e['kind'],e['source']))
def filtered(r,n,lo,hi):
    sos=butter(2,[lo,hi],btype='bandpass',fs=RATE,output='sos')
    x=sosfilt(sos,r.standard_normal(n)).astype(np.float32)
    return x/max(.001,float(np.sqrt(np.mean(x*x))))
def envelope(n,attack=.008,release=.09):
    t=np.arange(n,dtype=np.float32)/RATE
    return (1-np.exp(-t/max(.001,attack)))*np.exp(-t/max(.001,release))
def ambience(sc,n,seed):
    r=rng_for(seed,sc['location'],sc['id'],'ambience')
    loc=sc['location'];weather=sc['weather'];t=np.arange(n,dtype=np.float32)/RATE
    if loc=='room':x=.0015*filtered(r,n,55,360)
    elif loc in ('river','bridge'):x=.0048*filtered(r,n,110,1450)+.0018*filtered(r,n,55,200)
    elif loc in ('grove','garden'):x=.0034*filtered(r,n,100,860)
    elif loc in ('market','village'):x=.0028*filtered(r,n,130,1000)
    else:x=.0033*filtered(r,n,80,650)
    x*=.75+.25*np.sin(2*np.pi*.23*t+.7)**2
    if weather=='rain':x+=.0065*filtered(r,n,450,6400)+.002*filtered(r,n,90,450)
    # quiet original tonal score; motion/scene genre influences chord, not copyrighted music
    notes=(196.,233.08,293.66) if sc['mood']=='storm' else (261.63,329.63,392.)
    for i,f in enumerate(notes):
        env=(.55+.45*np.sin(2*np.pi*(.17+.035*i)*t+i)**2)
        x+=.0027*env*(np.sin(2*np.pi*f*t+i)+.15*np.sin(2*np.pi*2*f*t+i))
    # Fade both boundaries smoothly; original dialogue itself is never faded.
    fade=min(round(.16*RATE),n//2)
    if fade:
        ramp=np.sin(np.linspace(0,np.pi/2,fade,dtype=np.float32))**2
        x[:fade]*=ramp;x[-fade:]*=ramp[::-1]
    return x.astype(np.float32)
def effect(e,loc,seed):
    kind=e['kind'];r=rng_for(seed,e['scene'],e['actor'],e['kind'],e['sample'],e['source'])
    dur={'footstep':.19,'landing':.28,'cloth':.34,'lantern-pickup':.22,'lantern-release':.30}[kind]
    n=round(dur*RATE);t=np.arange(n,dtype=np.float32)/RATE
    if kind in ('footstep','landing'):
        f=75 if kind=='landing' else 105;level=.045 if kind=='landing' else .023
        hi=2100 if loc in ('room','market','bridge') else 1200
        x=level*envelope(n,.003,.037)*(np.sin(2*np.pi*f*t)*.66+.28*filtered(r,n,85,hi))
    elif kind=='cloth':x=.008*envelope(n,.045,.10)*filtered(r,n,400,2600)
    else:
        x=.019*envelope(n,.002,.045)*(np.sin(2*np.pi*610*t)*.53+np.sin(2*np.pi*1070*t)*.24+.15*filtered(r,n,800,4800))
        if kind=='lantern-release':x+=.017*envelope(n,.003,.033)*np.sin(2*np.pi*140*t)
    # Guarantee click-free start/end, including short synthesized contact sounds.
    fade=min(240,n//2);x[-fade:]*=np.linspace(1,0,fade,dtype=np.float32);return x.astype(np.float32)
def duck_curve(rows,n):
    env=np.zeros(n,np.float32);attack=round(.14*RATE);release=round(.30*RATE)
    for r in rows:
        a,b=r['start_sample'],r['end_sample'];env[a:b]=1.
        l=max(0,a-attack);h=min(n,b+release)
        if a>l:
            phase=np.arange(l,a,dtype=np.float32)-(a-attack)
            env[l:a]=np.maximum(env[l:a],np.sin(np.pi/2*phase/attack)**2)
        if h>b:
            phase=np.arange(b,h,dtype=np.float32)-b
            env[b:h]=np.maximum(env[b:h],np.cos(np.pi/2*phase/release)**2)
    return env
def mix(cfg,rows,n,directors,out=None):
    voice=np.zeros(n,np.float32);bed=np.zeros(n,np.float32);fx=np.zeros(n,np.float32);events=[]
    for r in rows:
        a,b=r['start_sample'],r['end_sample']
        if b-a!=len(r['wave']) or a<0 or b>n:raise ValueError('Dialogue clock mismatch')
        voice[a:b]=r['wave']
    for sc,d in zip(cfg['scenes'],directors):
        a=sc['start_sample'];nn=sc['samples'];bed[a:a+nn]=ambience(sc,nn,cfg['seed'])
        for e in event_plan(sc,d):
            j=a+e['sample'];x=effect(e,sc['location'],cfg['seed']);length=min(len(x),a+nn-j)
            if length<=0:continue
            y=x[:length].copy()
            if length<len(x):
                taper=min(240,length);y[-taper:]*=np.linspace(1,0,taper,dtype=np.float32)
            fx[j:j+length]+=y;events.append({**e,'chapter_sample':j})
    env=duck_curve(rows,n);bed*=1-(1-10**(-12/20))*env;fx*=1-(1-10**(-6/20))*env
    other=bed+fx
    # Reduce only ambience/effects to fit headroom. Never resample or attenuate a voice cue.
    ceiling=max(.985,float(np.max(abs(voice))))
    safe=np.maximum(0.,ceiling-abs(voice));atten=np.minimum(1.,safe/np.maximum(1e-9,abs(other)))
    other*=atten;mixed=voice+other
    def rms(x):return round(20*math.log10(max(1e-8,float(np.sqrt(np.mean(x*x))))),2)
    correlation=[];min_snr=100.
    for r in rows:
        a,b=r['start_sample'],r['end_sample'];x=r['wave'];y=mixed[a:b]
        c=float(np.dot(x,y)/max(1e-9,np.linalg.norm(x)*np.linalg.norm(y)))
        snr=rms(x)-rms(other[a:b]);min_snr=min(min_snr,snr)
        correlation.append({'id':r['id'],'same_clock':np.array_equal(voice[a:b],x),'correlation':round(c,6),'dialogue_to_background_db':round(snr,2)})
    peak=float(np.max(abs(mixed)))
    ok=np.isfinite(mixed).all() and peak<1 and all(v['same_clock'] and v['correlation']>.97 for v in correlation) and min_snr>12
    qa={'status':'PASS' if ok else 'FAIL','sample_rate':RATE,'samples':n,'peak':round(peak,6),'voice_rms_dbfs':rms(voice),'ambience_rms_dbfs':rms(bed),'sfx_rms_dbfs':rms(fx),
        'duck_ambience_db':12,'duck_sfx_db':6,'minimum_dialogue_to_background_db':round(min_snr,2),'dialogue':correlation,'events':events,
        'voice_synthesis':False,'note':'Numerical in-memory mix; original source PCM unchanged. Human listening review still required.'}
    if out is not None:
        if not ok:raise ValueError('Soundstage QA failed')
        wav_save(out/'mix.wav',mixed,RATE)
    return mixed,qa
