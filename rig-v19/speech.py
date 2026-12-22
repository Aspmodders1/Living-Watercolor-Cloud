"""Reuse the existing acoustically verified Hindi cue. No new speech API call.
Source samples and SHA256 must match; unsupported or review-required tracks reject.
"""
from pathlib import Path
import json,hashlib,wave,sys
import numpy as np
REPO=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(REPO/'lip-sync'))
from visemes import Track,SHAPES

class Speech:
    def __init__(self,wav=None,alignment=None):
        self.wav=Path(wav or REPO/'hybrid-v12/assets/qa-dialogue.wav')
        self.align=Path(alignment or REPO/'hybrid-v12/assets/qa-dialogue-alignment.json')
        d=json.loads(self.align.read_text());a=d.get('cue',d)
        if a.get('review_required') or a.get('alignment_mode')!='script-constrained-acoustic-ctc':raise ValueError('Acoustic alignment not approved')
        if not a.get('source_sha256') or hashlib.sha256(self.wav.read_bytes()).hexdigest()!=a['source_sha256']:raise ValueError('Audio digest mismatch')
        with wave.open(str(self.wav),'rb') as wf:
            if (wf.getnchannels(),wf.getsampwidth(),wf.getframerate(),wf.getnframes())!=(1,2,24000,a['samples']):raise ValueError('Audio clock mismatch')
            self.pcm=np.frombuffer(wf.readframes(wf.getnframes()),'<i2').copy()
        self.samples=len(self.pcm);self.rate=24000;self.track=Track(a['segments'],self.samples);self.seconds=self.samples/self.rate
        # Actual aligned REST intervals, rather than blink timings imposed
        # over speech. Require room for 55 ms close + 90 ms open and guard.
        self.blink_windows=[(float(x['start_sample'])/self.rate,float(x['end_sample'])/self.rate)
                            for x in a['segments'] if x['phone']=='REST' and x['end_sample']-x['start_sample']>=.20*self.rate]
    def blink_centers(self,offset=.06):
        return [offset+(a+b)*.5 for a,b in self.blink_windows[:2]]
    def frame(self,t):
        n=round(t*self.rate);phone,viseme,s=self.track.sample(n)
        w,op,rd,teeth,tongue,closure=s
        shape=(float(np.clip(op/8.,0,1)),float(rd),float(np.clip((w-8.)/3.,0,1)))
        return shape,float(closure),float(teeth),float(tongue),phone,viseme

