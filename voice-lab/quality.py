"""Audio technical QA. Measures are not subjective naturalness or emotion ratings."""
import json,math,subprocess,unicodedata,wave
from pathlib import Path
import numpy as np

def wav_read(p):
    with wave.open(str(p),'rb') as f:
        if f.getnchannels()!=1 or f.getsampwidth()!=2:raise ValueError('Expected mono PCM16 WAV')
        return np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768,f.getframerate()
def wav_save(p,x,sr):
    x=np.asarray(x,dtype=np.float32).reshape(-1)
    if not len(x) or not np.isfinite(x).all():raise ValueError('Empty/non-finite audio')
    with wave.open(str(p),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes(np.round(np.clip(x,-.999969,.999969)*32767).astype('<i2').tobytes())
def invoke(args):
    p=subprocess.run([str(x) for x in args],capture_output=True)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace')[-2500:])
    return p
def normalize_transcript(s):
    s=unicodedata.normalize('NFC',s)
    return ''.join(c for c in s if not unicodedata.category(c).startswith(('P','Z')) and not c.isspace())
def cer(ref,pred):
    a=normalize_transcript(ref);b=normalize_transcript(pred)
    d=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        n=[i]
        for j,y in enumerate(b,1):n.append(min(n[-1]+1,d[j]+1,d[j-1]+(x!=y)))
        d=n
    return round(d[-1]/max(len(a),1),4)
def metrics(path):
    x,sr=wav_read(path);peak=float(np.max(np.abs(x)));rms=float(np.sqrt(np.mean(x*x)))
    # Relative end/silence measurements (20ms RMS frames). Preserve internal pauses.
    k=max(1,int(sr*.02));nb=len(x)//k
    envelopes=np.sqrt(np.mean(x[:nb*k].reshape(nb,k)**2,axis=1)) if nb else np.array([rms])
    active=envelopes>max(.004,peak*.025);idx=np.flatnonzero(active)
    # Acoustic variability descriptor, NOT a naturalness rating.
    db=20*np.log10(np.maximum(envelopes[active],1e-7))
    return {'sample_rate':sr,'duration_s':round(len(x)/sr,3),'peak_dbfs':round(20*math.log10(max(peak,1e-9)),2),
        'rms_dbfs':round(20*math.log10(max(rms,1e-9)),2),'clipped_samples':int((np.abs(x)>=.999).sum()),
        'active_fraction':round(float(active.mean()),3),'rms_range_db':round(float(np.percentile(db,90)-np.percentile(db,10)),2) if len(db)>1 else 0,
        'leading_silence_s':round(idx[0]*.02,3) if len(idx) else round(len(x)/sr,3),
        'trailing_silence_s':round((len(envelopes)-1-idx[-1])*.02,3) if len(idx) else round(len(x)/sr,3)}
def master(raw,out):
    x,sr=wav_read(raw);peak=float(np.max(np.abs(x)))
    if peak<.008:raise ValueError('No usable signal')
    k=max(1,int(sr*.02));n=len(x)//k;amps=np.sqrt(np.mean(x[:n*k].reshape(n,k)**2,axis=1))
    active=np.flatnonzero(amps>max(.003,peak*.015))
    if not len(active):raise ValueError('No speech activity')
    # Trim only the outside, keeping 120ms pre-roll and 180ms tail; leave expressive internal silence intact.
    lo=max(0,active[0]*k-round(.12*sr));hi=min(len(x),(active[-1]+1)*k+round(.18*sr));x=x[lo:hi].copy()
    fade=min(round(.012*sr),len(x)//2);x[:fade]*=np.linspace(0,1,fade);x[-fade:]*=np.linspace(1,0,fade)
    temp=out.with_suffix('.trim.wav');wav_save(temp,x,sr)
    try:
        # Dynamic filter used only for equal-level audition. Raw output is retained untouched.
        invoke(['ffmpeg','-y','-loglevel','error','-i',temp,'-af','highpass=f=55,loudnorm=I=-18:TP=-1.5:LRA=9','-ar','24000','-ac','1','-c:a','pcm_s16le',out])
    finally:temp.unlink(missing_ok=True)
    m=metrics(out)
    m['technical_pass']=bool(.5<=m['duration_s']<=25 and m['clipped_samples']==0 and m['active_fraction']>=.12 and m['rms_dbfs']>-36 and m['peak_dbfs']<=-.7)
    return m
