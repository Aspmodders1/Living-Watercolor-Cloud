"""Action-aware automatic framing, speaker and reaction coverage."""
from PIL import Image
from motion import clamp,ease,pulse
def plan(sc,d,t,states):
    # Wide coverage during locomotion/physical action, then dialogue medium shots.
    action_weight=max(max(s.get('action_weight',0.),clamp(s['speed']*2)) for s in states.values());active_actions=action_weight>.2
    xs=[s['root'][0] for s in states.values()];feet=max(s['root'][1]+s['air_height'] for s in states.values())
    heads=[s['root'][1]-345*s['root'][2] for s in states.values()]
    cx=(min(xs)+max(xs))/2;cy=(min(heads)+feet)/2
    zoom=1.05
    mode='wide-action' if active_actions else 'establishing'
    if action_weight<1:
        for r in sc['rows']:
            amount=pulse(t,r['local_start']-.35,r['local_end']+.45,.7)*(1-action_weight)
            if amount:
                x,y,z=states[r['character']]['root'];maxzoom=1.38 if len(states)>1 else 1.53
                zoom+=amount*(maxzoom-1.05);cx+=(x-cx)*amount*.45;cy+=(y-235*z-cy)*amount*.55
                mode='speaker-medium'
    # Limit horizontal clipping of all actors on wide shots.
    if active_actions:
        limit=max(1.,720/max(1,max(xs)-min(xs)+220))
        zoom=zoom+(min(zoom,limit)-zoom)*action_weight
    return cx,cy,zoom,mode
def camera(im,sc,d,t,states):
    w,h=im.size;cx,cy,z,mode=plan(sc,d,t,states)
    cw,ch=round(w/z),round(h/z);left=int(clamp(cx*w/720-cw/2,0,w-cw));top=int(clamp(cy*h/1280-ch/2,0,h-ch))
    return im.crop((left,top,left+cw,top+ch)).resize((w,h),Image.Resampling.BICUBIC),mode
