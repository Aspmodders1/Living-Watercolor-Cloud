#!/usr/bin/env python3
"""Objective speech prosody descriptors. No speaker biometric or emotion identification."""
import argparse,json,wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
SR=24000
def read_wav(p):
    with wave.open(str(p),'rb') as f:
        assert f.getnchannels()==1 and f.getsampwidth()==2
        return np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768,f.getframerate()
def runs(a):
    a=np.asarray(a,dtype=bool)
    edges=np.flatnonzero(np.diff(np.r_[False,a,False].astype(np.int8)))
    return [(int(x),int(y)) for x,y in edges.reshape(-1,2)]
def quantiles(x):
    return [round(float(z),3) for z in np.percentile(x,[10,25,50,75,90])] if len(x) else []
def measure(p):
    x,sr=read_wav(p)
    if sr!=SR:raise ValueError('Need 24 kHz PCM')
    # 20 ms RMS, 50 ms pitch window stepped at 20 ms; use YIN-like CMND minimum.
    n=len(x)//480
    rms=np.sqrt(np.mean(x[:n*480].reshape(n,480)**2,axis=1))
    db=20*np.log10(np.maximum(rms,1e-9))
    cutoff=max(-45.,float(np.percentile(db,90))-28)
    active=db>cutoff
    valid=np.flatnonzero(active)
    pauses=[(b-a)*.02 for a,b in runs(~active) if a>0 and b<n and b-a>=6]
    voiced=np.zeros(n,dtype=np.float64)+np.nan
    y=resample_poly(x,1,2)
    # 12kHz; compare a 30ms segment against lagged samples up to 200 (60Hz).
    win=360;lag_max=200;lag_min=23
    a=np.pad(y,(win//2,win//2+lag_max))
    for i in np.flatnonzero(active):
        st=i*240;frame=a[st:st+win+lag_max]
        if len(frame)!=win+lag_max:continue
        v=frame[:win].astype(np.float64);v=v-v.mean()
        if np.sqrt(np.mean(v*v))<.003:continue
        t=np.lib.stride_tricks.sliding_window_view(frame,win).astype(np.float64)
        t=t-t.mean(axis=1,keepdims=True)
        d=np.mean((t-v)**2,axis=1)
        cm=np.ones(lag_max+1)
        cm[1:]=d[1:]*np.arange(1,lag_max+1)/np.maximum(np.cumsum(d[1:]),1e-12)
        local=np.where((cm[1:-1]<=cm[:-2]) & (cm[1:-1]<cm[2:]))[0]+1
        candidates=local[(local>=lag_min)&(local<lag_max)&(cm[local]<.24)]
        if len(candidates)==0:continue
        k=int(candidates[0])
        # Parabolic refinement.
        den=cm[k-1]-2*cm[k]+cm[k+1]
        delay=k+.5*(cm[k-1]-cm[k+1])/den if abs(den)>1e-10 else k
        f=12000/delay
        if 60<=f<=520:voiced[i]=f
    # Remove isolated pitch outliers; pitch only measured on periodic voiced frames.
    for i in range(1,n-1):
        if np.isfinite(voiced[i]) and np.isfinite(voiced[i-1]) and np.isfinite(voiced[i+1]):
            a0,b0,c0=np.log2(voiced[i-1:i+2])
            if abs(a0-c0)<.18 and abs(b0-(a0+c0)/2)>.55:voiced[i]=np.sqrt(voiced[i-1]*voiced[i+1])
    f0=voiced[np.isfinite(voiced)]
    pitches=12*np.log2(f0/np.median(f0)) if len(f0) else np.array([])
    d=np.abs(12*np.diff(np.log2(voiced)))
    adj=d[np.isfinite(d)&(d<5)]
    return {'duration_s':round(len(x)/sr,3),'active_s':round(active.sum()*.02,3),'active_fraction':round(float(active.mean()),4),
            'peak_dbfs':round(20*np.log10(max(1e-9,float(np.max(np.abs(x))))),2),'overall_rms_dbfs':round(20*np.log10(max(1e-9,float(np.sqrt(np.mean(x*x))))),2),
            'voiced_fraction_of_active':round(len(f0)/max(1,len(valid)),4),
            'f0_quantiles_hz':quantiles(f0),'f0_relative_quantiles_semitones':quantiles(pitches),
            'pitch_span_p90_p10_semitones':round(float(np.percentile(pitches,90)-np.percentile(pitches,10)),2) if len(pitches) else None,
            'pitch_step_p50_semitones':round(float(np.median(adj)),3) if len(adj) else None,
            'active_rms_quantiles_dbfs':quantiles(db[active]),'active_rms_span_db':round(float(np.percentile(db[active],90)-np.percentile(db[active],10)),2) if len(valid) else None,
            'internal_pauses_count':len(pauses),'internal_pauses_s_quantiles':quantiles(pauses),'internal_pause_total_s':round(sum(pauses),3),
            'internal_short_pauses_count':sum(.12<=p<.5 for p in pauses),'internal_long_pauses_count':sum(p>=.5 for p in pauses),'pause_per_active_min':round(len(pauses)/max(.01,active.sum()*.02)*60,2),
            'activity_threshold_dbfs':round(cutoff,2)}
def main():
 p=argparse.ArgumentParser();p.add_argument('files',type=Path,nargs='+');p.add_argument('--output',type=Path);a=p.parse_args()
 r={f.name:measure(f) for f in a.files}
 if a.output:a.output.write_text(json.dumps(r,indent=2))
 print(json.dumps(r,indent=2))
if __name__=='__main__':main()
