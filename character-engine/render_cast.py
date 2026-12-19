#!/usr/bin/env python3
"""V4 character-engine preview/render. Existing V3 code stays unmodified."""
import argparse,bisect,copy,hashlib,json,math,sys,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageChops
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
from pipeline import RATE,read_json,dump,schedule,mix_audio,verify_clock,transition,invoke
from master import measure
from story_render import paint_background,field_noise,lantern,particles
from scene_bridge import SpeakerTimeline
from visemes import SHAPES,classify
from motion import Director,clamp,ease,pulse
from catalog import resolve,load_catalog,identity_hash,AGES
from compile_cast import compile_cast,validate_alignment
from rig import paint,geometry

def font(size,bold=False):
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf','/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf'):
        if Path(path).exists():return ImageFont.truetype(path,size)
    return ImageFont.load_default(size=size)
def model_sheet(catalog,out):
    """Rendered from the exact same dynamic rig, not external illustrations."""
    def art(cid,outfit='default'):
        p=resolve(catalog,cid,outfit);z=2.05*AGES[p['age']][0]
        a={'character':cid,'motion':'idle','emotion':'kind','from':[360,1150,z],'to':[360,1150,z]}
        d=Director({'duration':3,'cast':[a]},[],catalog,108)
        s=d.sample(cid,1.35,32400,SHAPES['REST'],'REST')
        bg=(242,228,205);im=Image.new('RGB',(720,1280),bg)
        paint(im,p,s)
        box=ImageChops.difference(im,Image.new('RGB',im.size,bg)).getbbox()
        # crop the complete figure and a head/shoulder study; same underlying identity.
        full=im.crop((box[0]-10,box[1]-10,box[2]+10,box[3]+10));head=full.crop((0,0,full.width,int(full.height*.42)))
        return full,head
    n=len(catalog);cols=min(3,n);rows=math.ceil(n/cols);tw,th=460,445
    sheet=Image.new('RGB',(cols*tw,rows*th+74),(232,219,196));draw=ImageDraw.Draw(sheet)
    draw.text((22,18),'Living Watercolor — character library' if n>1 else 'Character preview',font=font(30,True),fill=(59,51,43))
    def place(img,bounds,canvas):
        a,b,c,d=bounds
        img.thumbnail((c-a,d-b),Image.Resampling.LANCZOS);canvas.paste(img,(a+(c-a-img.width)//2,b+(d-b-img.height)//2))
    for j,(cid,p) in enumerate(catalog.items()):
        x=j%cols*tw;y=j//cols*th+74
        draw.rounded_rectangle((x+6,y+6,x+tw-6,y+th-6),radius=18,fill=(242,228,205),outline=(190,169,143),width=2)
        full,head=art(cid)
        place(full,(x+12,y+20,x+215,y+375),sheet);place(head,(x+216,y+30,x+tw-10,y+335),sheet)
        draw.text((x+18,y+389),cid.capitalize()+'  |  '+p['age'].capitalize(),font=font(21,True),fill=(70,55,43))
        draw.text((x+18,y+417),p['hair'].replace('_',' ')+' · '+p['wardrobe']['default']['kind'],font=font(17),fill=(113,91,70))
    sheet.save(out/'character-sheet.png')
    # Optional wardrobe comparisons for profiles with multiple approved outfits.
    candidates=[k for k,p in catalog.items() if len(p['wardrobe'])>1]
    if candidates:
        cid=candidates[0];names=list(catalog[cid]['wardrobe']);sheet=Image.new('RGB',(430*len(names),620),(242,228,205));draw=ImageDraw.Draw(sheet)
        for j,name in enumerate(names):
            f,h=art(cid,name);place(f,(430*j+10,65,430*j+420,555),sheet)
            draw.text((430*j+20,15),cid.capitalize()+' — '+name,font=font(22,True),fill=(59,51,43))
            draw.text((430*j+20,581),'Same identity / new wardrobe',font=font(16),fill=(90,71,51))
        sheet.save(out/'wardrobe-continuity.png')

def shot_camera(im,sc,d,t):
    # Keep both performers within frame. Gentle speaker-biased motion, no extreme crop.
    w,h=im.size;u=ease(t/sc['duration']);cam=sc['camera'];z=cam['from']*(1-u)+cam['to']*u;cx,cy=cam['focus']
    for r in sc['rows']:
        amount=pulse(t,r['local_start']-.5,r['local_end']+.5,.5)
        if not amount:continue
        (x,y,s),_=d.gaits[r['character']].root(t)
        z+=amount*.15;cx+=(x-cx)*amount*.13
    cw,ch=round(w/z),round(h/z);left=int(clamp(cx*w/720-cw/2,0,w-cw));top=int(clamp(cy*h/1280-ch/2,0,h-ch))
    return im.crop((left,top,left+cw,top+ch)).resize((w,h),Image.Resampling.BICUBIC)

def frame(sc,cfg,d,t,center,bg,grain,timeline):
    im=bg.copy();states={}
    for a in sc['cast']:
        cid=a['character'];_,v,m=timeline.sample(cid,center);states[cid]=d.sample(cid,t,center,m,v)
    for cid,s in sorted(states.items(),key=lambda it:it[1]['root'][1]):
        held=sc.get('prop',{}).get('owner')==cid
        hand,z,_,_=paint(im,sc['profiles'][cid],s,holding=held)
        if held:
            gl=sc['prop']['glow'];u=ease(t/sc['duration'])
            lantern(im,hand,z,gl[0]*(1-u)+gl[1]*u,t,cfg['seed'])
    particles(im,sc,t,cfg['seed'])
    a=np.asarray(im,dtype=np.float32);light=a.mean(axis=2);a+=grain[:,:,None]*(.73+(255-light)/115)[:,:,None]
    return shot_camera(Image.fromarray(np.uint8(np.clip(a,0,255))),sc,d,t),states

def geometry_qa(cfg,directors):
    n=0;err=slip=boneerr=0.
    for sc,d in zip(cfg['scenes'],directors):
        for cid,p in sc['profiles'].items():
            prev=None
            for i in range(round(sc['duration']*120)+1):
                s=d.sample(cid,i/120,i*200,SHAPES['REST'],'REST');g=geometry(p,s)
                x,y,z=s['root'];f=s['facing']
                for side,leg in g['legs'].items():
                    n+=1;err=max(err,leg['reach_error'])
                    boneerr=max(boneerr,abs(math.dist(leg['hip'],leg['knee'])-leg['l1']),abs(math.dist(leg['knee'],leg['ankle'])-leg['l2']))
                    q=(x+f*leg['ankle'][0]*z,y+(leg['ankle'][1]-360)*z)
                    leg['retarget_world']=q
                    if prev and leg['planted'] and prev[side]['planted'] and math.dist(leg['target_world'],prev[side]['target_world'])<1e-6:
                        slip=max(slip,math.dist(q,prev[side]['retarget_world']))
                prev=g['legs']
    if err>1 or slip>.25 or boneerr>.001:raise RuntimeError(f'Character retarget QA failed {err} {slip} {boneerr}')
    return {'hz':120,'leg_samples':n,'max_retargeted_reach_error_world':round(err,6),'max_planted_slip_world':round(slip,6),'max_local_bone_length_error':round(boneerr,6)}

def mux_master(video,out,rows,n,fps):
    before=measure(out/'mix.wav');gain=clamp(-15.7-before['integrated_lufs'],-8,8)
    final=out/'character-engine-demo.mp4'
    for j in range(3):
        invoke(['ffmpeg','-y','-loglevel','error','-i',video,'-i',out/'mix.wav','-i',out/'dialogue-hi.srt','-map','0:v','-map','1:a','-map','2:s','-c:v','copy',
                '-af',f'volume={gain:.3f}dB,alimiter=limit=0.80:attack=5:release=80:level=false:latency=true',
                '-ar',str(RATE),'-c:a','aac','-b:a','160k','-c:s','mov_text','-metadata:s:s:0','language=hin','-movflags','+faststart',final])
        after=measure(final)
        if -16.1<=after['integrated_lufs']<=-14.0 and after['true_peak_dbfs']<=-.8:break
        gain=clamp(gain+(-15.2-after['integrated_lufs']),-8,8)
    lags=verify_clock(final,rows,n,fps,out)
    if any(abs(r['lag_samples'])>RATE//fps or r['correlation']<.93 for r in lags):raise RuntimeError('Audio clock failed')
    return {'before':before,'after':after,'gain_db':round(gain,3),'loudness_pass':-16.1<=after['integrated_lufs']<=-14 and after['true_peak_dbfs']<=-.8,'audio_clock':lags},final

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--catalog',type=Path,default=ROOT/'character-engine/demo-catalog.json')
    p.add_argument('--story',type=Path,default=ROOT/'character-engine/demo-story.json')
    p.add_argument('--alignment',type=Path,default=ROOT/'character-engine/demo-alignment.json')
    p.add_argument('--out',type=Path,required=True);p.add_argument('--width',type=int,choices=(360,540,720));p.add_argument('--samples',type=int,choices=(1,2),default=2);p.add_argument('--sheet-only',action='store_true')
    args=p.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    catalog=load_catalog(args.catalog);model_sheet(catalog,out)
    if args.sheet_only:return
    cfg,b=compile_cast(args.story,args.catalog);al=read_json(args.alignment);validate_alignment(cfg,al)
    rows,n=schedule(cfg,al,b);fps=cfg['fps'];spf=RATE//fps;timeline=SpeakerTimeline(rows)
    w=args.width or cfg['width'];h=round(w*16/9/2)*2;grain=field_noise(w,h,cfg['seed'])
    ds=[Director(sc,sc['rows'],cfg['characters'],cfg['seed']+i,b['scenes'].get(sc['id'])) for i,sc in enumerate(cfg['scenes'])]
    gqa=geometry_qa(cfg,ds);gain,mixqa=mix_audio(cfg,rows,n,ds,out)
    video=out/'silent.mp4';ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{w}x{h}','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(video)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
    prev=None;frames=0;trace=[];identities={};seen={r['id']:set() for r in rows};speakers=set()
    try:
      for i,(sc,d) in enumerate(zip(cfg['scenes'],ds)):
        bg=paint_background((w,h),sc,cfg['seed']+(i+1)*79);print(f'Render {i+1}: {sc["id"]} ({sc["frames"]} frames)',flush=True)
        for cid,p in sc['profiles'].items():
            identities.setdefault(cid,[]).append({'scene':sc['id'],'identity_hash':p['identity_hash'],'outfit':p['outfit_id']})
        for j in range(sc['frames']):
            t=(j+.5)/fps;center=sc['start_sample']+j*spf+spf//2;acc=None
            for k in range(args.samples):
                offset=((k+.5)/args.samples-.5)*.55/fps
                im,states=frame(sc,cfg,d,clamp(t+offset,0,sc['duration']),center,bg,grain,timeline)
                a=np.asarray(im,dtype=np.float32);acc=a if acc is None else acc+a
            im=Image.fromarray(np.uint8(np.clip(acc/args.samples,0,255)))
            if prev is not None and t<.28:im=transition(prev,im,t/.28,'water-bleed',grain)
            active=[r for r in sc['rows'] if r['start_sample']<=center<r['end_sample']]
            if len(active)>1:raise ValueError('Overlapping voices')
            for cid,s in states.items():
                if not any(r['character']==cid for r in active) and s['viseme']!='REST':raise ValueError('Listener mouth moved')
                if s['viseme']!='REST':speakers.add(cid)
            for r in active:
                k=bisect.bisect_right([s['end_sample'] for s in r['segments']],center-r['start_sample']);seen[r['id']].add(k)
            trace.append({'frame':frames,'scene':sc['id'],'active':[r['character'] for r in active],'visemes':{k:v['viseme'] for k,v in states.items()}})
            ff.stdin.write(im.tobytes());frames+=1
        prev=im.copy()
      ff.stdin.close();err=ff.stderr.read()
      if ff.wait():raise RuntimeError(err.decode(errors='replace'))
    except BaseException:ff.kill();ff.wait();raise
    mastering,final=mux_master(video,out,rows,n,fps)
    coverage=[]
    for r in rows:
        phones=[(i,s) for i,s in enumerate(r['segments']) if s['phone']!='REST']
        long=[i for i,s in phones if s['end_sample']-s['start_sample']>=spf]
        missed=[i for i in long if i not in seen[r['id']]]
        coverage.append({'id':r['id'],'actor':r['character'],'phones':len(phones),'covered':sum(i in seen[r['id']] for i,s in phones),'long_phones':len(long),'missing_long':missed,'review_required':r['review_required']})
    continuous=all(len({x['identity_hash'] for x in v})==1 for v in identities.values())
    qa={'status':'PASS','duration_s':n/RATE,'resolution':[w,h],'fps':fps,'frames':frames,'scenes':len(cfg['scenes']),'rendered_characters':len(identities),
        'speaking_characters':len(speakers),'speaker_isolation_frames':len(trace),'identity_continuity_pass':continuous,
        'identity_trace':identities,'geometry':gqa,'phoneme_coverage':coverage,'voice_cues':len(rows),'audio':mastering,
        'source_alignment':{'model':al['model'],'revision':al['model_revision'],'provenance':al.get('provenance','new input'),'recast_demo_audio':all(r.get('recast_for_rig_test',False) for r in rows)},
        'same_source_audio_sha256':{r['id']:r['source_sha256'] for r in rows},
        'unmapped_phones':sorted({s['phone'] for r in rows for s in r['segments'] if classify(s['phone'])=='GENERIC'}),
        'human_timing_and_visual_review_required':True}
    if not continuous or frames*spf!=n or any(x['missing_long'] for x in coverage) or not mastering['loudness_pass']:qa['status']='FAIL'
    dump(out/'character-QA.json',qa);dump(out/'frame-trace.json',trace);video.unlink();(out/'mix.wav').unlink()
    print(json.dumps({k:v for k,v in qa.items() if k not in ('identity_trace','phoneme_coverage','same_source_audio_sha256','audio')},ensure_ascii=False,indent=2),flush=True)
    if qa['status']!='PASS':raise RuntimeError('Character QA failed')
if __name__=='__main__':main()
