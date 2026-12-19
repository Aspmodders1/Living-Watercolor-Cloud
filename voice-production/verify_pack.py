#!/usr/bin/env python3
"""Verify the complete voice pack and its sample-exact audio assembly."""
import argparse,hashlib,json,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'voice-lab'))
from quality import wav_read,metrics

def verify(root):
    pack=json.loads((root/'voice-pack.json').read_text(encoding='utf-8'));clock=pack['clock'];cues=clock['cues'];mix,sr=wav_read(root/'dialogue-only.wav')
    expect=np.zeros(len(mix),dtype=np.float32)
    gates={'cue_count':len(cues)==len(pack['takes'])==11,'24khz':sr==clock['sample_rate']==24000,
           'duration':len(mix)==clock['duration_samples'],'valid_clip_hashes':True,'no_overlaps':True,'exact_clip_lengths':True,'no_clipping':True}
    prev_end=0
    for q in cues:
        path=(root/q['file']).resolve()
        if not path.is_relative_to(root.resolve()):raise ValueError('Invalid file')
        x,r=wav_read(path);a=q['start_sample'];b=a+q['length_samples']
        gates['valid_clip_hashes'] &= hashlib.sha256(path.read_bytes()).hexdigest()==q['sha256']
        gates['no_overlaps'] &= a>=prev_end and b<=len(mix)
        gates['exact_clip_lengths'] &= len(x)==q['length_samples'] and r==sr
        gates['no_clipping'] &= metrics(path)['clipped_samples']==0
        if len(x)==b-a and 0<=a<=b<=len(mix):expect[a:b]=x
        prev_end=b
    # PCM quantization in wav_save can differ by one least significant bit.
    gates['mix_matches_cues']=bool(np.max(np.abs(mix-expect))<2/32768)
    return {'checks':gates,'technical_pack_status':'PASS' if all(gates.values()) else 'FAIL','automated_recognition':pack['automated_screen'],'screened_cues':sum(x['automated_screen_pass'] for x in pack['takes']),'cue_count':len(cues),'duration_seconds':len(mix)/sr,'human_listening_required':True}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args()
    r=verify(a.root);(a.root/'pack-QA.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));raise SystemExit(r['technical_pack_status']!='PASS')
