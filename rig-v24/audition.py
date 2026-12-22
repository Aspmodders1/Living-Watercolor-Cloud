"""Clothed V24 body audition with original approved V23 head.
Blender-native stills and continuous motion render, no naked donor output.
"""
import argparse,sys,json,math,os
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'rig-v19'),str(HERE.parent/'rig-v23')]
import kinematics as K
import portrait as P
from body import repaired,garment,EDGES
from retarget import D
from rig_mesh import armature,mesh,bind,material,loft,blend
from demo import scene_setup,hide,camera
from pose import pose_rig
from locomotion import walk
from grip import cup as calibrated_cup
from mathutils import Vector

def setup(variant=0,return_assets=False,fitted_cloth=False):
    rig=armature('Anaya V24 skeleton' if variant==0 else 'Meera V24 skeleton');q,w,report=repaired();q,labels=garment(q,w)
    skin_rgb=(.29,.139,.077) if variant==0 else (.37,.193,.115)
    skin=material('Character skin matched to portrait',skin_rgb,.59,.06)
    shader=skin.node_tree.nodes.get('Principled BSDF')
    if 'Subsurface Weight' in shader.inputs:shader.inputs['Subsurface Weight'].default_value=.032
    cloth=material('Woven fitted tunic',(.027,.082,.082) if variant==0 else (.34,.105,.048),.88,.14)
    pants=material('Woven trousers',(.045,.055,.067) if variant==0 else (.11,.065,.048),.9,.10)
    shoe=material('Dark matte walking shoes',(.034,.026,.018),.84,.12)
    body=mesh('V24 dressed continuous donor body',q,D['faces'],[skin,cloth,pants,shoe],labels);bind(body,rig,w)
    sub=body.modifiers.new('Smooth body silhouette','SUBSURF');sub.levels=1;sub.render_levels=1
    # Keep the dense body only for numeric motion QA, not visibly layered
    # through the new tunic. Actual visible garment pieces are separate.
    body.hide_render=True
    af=np.array([sum(v for k,v in row.items() if k.startswith(('upper_arm.','forearm.','hand.','index.','middle.','ring.','little.','thumb.'))) for row in w])
    vf=[];vm=[]
    for f,label in zip(D['faces'],labels):
        idx=list(f);z=float(q[idx,2].mean())
        if ((fitted_cloth and label in (0,1,2)) or (label==0 or (label==1 and af[idx].mean()>.50) or (label==2 and .105<z<.955) or (label==1 and z<1.02 and af[idx].mean()<.35))):
            vf.append(f);vm.append(label)
    # Relax the trouser fabric circumferentially around the actual leg axis.
    visual_q=q.copy()
    leg_ids=set(i for f,label in zip(vf,vm) if label==2 for i in f)
    for i in leg_ids:
        point=q[i];side='L' if point[0]>0 else 'R'
        names=['thigh.'+side,'shin.'+side]
        candidates=[]
        for name in names:
            a,b=K.REST[name];u=float(np.clip((point-a)@(b-a)/((b-a)@(b-a)),0,1));center=a+(b-a)*u
            candidates.append((np.linalg.norm(point-center),center))
        _,center=min(candidates,key=lambda x:x[0]);rad=point-center
        extra=.015*(.30+.70*np.clip((point[2]-.12)/.65,0,1))*np.clip((.96-point[2])/.10,0,1)
        visual_q[i]+=K.unit(rad)*extra*(.35 if fitted_cloth else 1.)
    if fitted_cloth:
        from cloth_motion import fit_top
        visual_q=fit_top(visual_q,w,vf,vm)
    visible=mesh('Exposed arms and trouser panels',visual_q,vf,[skin,cloth,pants,shoe],vm);bind(visible,rig,w)
    sm=visible.modifiers.new('Panel smoothing','SUBSURF');sm.levels=1;sm.render_levels=1
    if fitted_cloth:
        from cloth_motion import add_folds
        cloth_keys=add_folds(visible,visual_q,w,vf,vm)
    # Loose original tunic over the fitted donor shell: cloth conceals
    # anatomical contour, with weighted shoulder line and a relaxed hem.
    rings=[]
    for z,rx,ry,cy,wg in [
      (.93,.247,.180,.002,{'pelvis':1.}),(.96,.244,.180,.002,{'pelvis':1.}),
      (.99,.233,.167,0,{'pelvis':1.}),(1.04,.218,.151,-.012,blend('pelvis','spine',.25)),
      (1.14,.210,.160,-.015,blend('pelvis','spine',.80)),(1.23,.238,.179,-.020,blend('spine','chest',.45)),
      (1.30,.242,.158,-.015,{'chest':1.}),(1.36,.225,.128,-.009,{'chest':1.}),
      (1.397,.155,.102,-.006,{'chest':1.}),(1.422,.082,.074,.012,{'neck':1.})]:
        rings.append(((0,cy,z),rx,ry,(0,0,1),wg))
    tunic=loft('Original relaxed teal tunic',rings,cloth,rig,64)
    # Open the hem instead of retaining loft's closing disk across legs.
    import bmesh
    bm=bmesh.new();bm.from_mesh(tunic.data)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if len(f.verts)>4],context='FACES_ONLY')
    bm.to_mesh(tunic.data);bm.free();tunic.data.update()
    sm=tunic.modifiers.new('Woven cloth silhouette','SUBSURF');sm.levels=1;sm.render_levels=2
    solid=tunic.modifiers.new('Fabric thickness','SOLIDIFY');solid.thickness=.003;solid.offset=-1
    if fitted_cloth:tunic.hide_render=True
    # Use one anatomical neck, fitted to a real open collar.
    # The previous overlapping skin cylinder caused a visible hard seam.
    from neckline import fitted_neck
    original_portrait=P.VERT.copy()
    P.VERT=fitted_neck(original_portrait)
    if variant:
        # A small original cheek/jaw variation, leaving the eyes and lips in place.
        z=P.VERT[:,2];x=P.VERT[:,0]
        weight=np.exp(-((z-1.567)/.037)**2)*np.clip((abs(x)-.045)/.035,0,1)
        P.VERT[:,0]*=1+.09*weight
    trim=material('Woven collar trim',(.035,.105,.101) if variant==0 else (.45,.16,.065),.87,.12)
    collar=loft('Fitted open woven collar',[
      ((0,.000,1.372 if fitted_cloth else 1.393),.104,.091,(0,0,1),{'chest':.45,'neck':.55}),
      ((0,.017,1.416),.088,.079,(0,0,1),{'neck':1.}),
      ((0,.020,1.453),.080,.074,(0,0,1),{'neck':1.}),
      ((0,.020,1.470),.078,.072,(0,0,1),{'neck':1.})],trim,rig,64)
    bm=bmesh.new();bm.from_mesh(collar.data)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if len(f.verts)>4],context='FACES_ONLY')
    bm.to_mesh(collar.data);bm.free();collar.data.update()
    sm=collar.modifiers.new('Soft collar edge','SUBSURF');sm.levels=1;sm.render_levels=2
    so=collar.modifiers.new('Woven collar thickness','SOLIDIFY');so.thickness=.003;so.offset=-1
    for side in ('L','R'):
        e,wrist=K.REST['forearm.'+side];axis=K.unit(wrist-e)
        rings=[]
        for u,rad in [(.23,.057),(.28,.055),(.39,.051),(.43,.049)]:
            rings.append((e+(wrist-e)*u,rad,rad*.91,axis,{'forearm.'+side:1.}))
        cuff=loft('Woven sleeve cuff '+side,rings,trim,rig,40)
        sm=cuff.modifiers.new('Rounded cuff','SUBSURF');sm.levels=1;sm.render_levels=1
        if fitted_cloth:cuff.hide_render=True
    # Model real shoe upper and sole as one snug rounded surface, hiding
    # individual donor toes without enormous toy-like spheres.
    sole=material('Shoe rubber sole',(.022,.018,.014),.92,.06)
    for side in ('L','R'):
        ankle=K.REST['foot.'+side][0];x,y,z=ankle
        vs=[];fs=[];ms=[];num=48
        for yy,rx,top in [(y+.063,.032,.095),(y+.037,.057,.122),(y-.015,.061,.125),(y-.090,.067,.082),(y-.164,.062,.061),(y-.218,.030,.045),(y-.231,.009,.025)]:
            for j in range(num):
                ang=2*math.pi*j/num
                h=.011+(top-.011)*max(0,math.sin(ang))**.78
                vs.append((x+rx*math.cos(ang),yy,h))
        for i in range(6):
            for j in range(num):fs.append((i*num+j,i*num+(j+1)%num,(i+1)*num+(j+1)%num,(i+1)*num+j));ms.append(1 if j>=num//2 else 0)
        fs += [tuple(reversed(range(num))),tuple(6*num+j for j in range(num))];ms += [0,0]
        ob=mesh('Fitted shoe '+side,vs,fs,[shoe,sole],ms);bind(ob,rig,[{'foot.'+side:1.}]*len(vs))
        sub=ob.modifiers.new('Rounded leather upper','SUBSURF');sub.levels=1;sub.render_levels=2
    head,keys=P.add_head(rig);eyes=P.add_eyes(rig);cap,fibres=P.add_hair(rig);brows=P.add_brows(rig);oral=P.add_oral(rig)
    P.VERT=original_portrait
    if variant:
        pigment=head.data.color_attributes['pigment']
        for d in pigment.data:
            c=np.asarray(d.color[:3]);d.color=(*np.clip(c*np.array([1.27,1.34,1.40]),0,1),1.)
        # Original honey-brown tint rather than an identical hair colour.
        mats=set(cap.data.materials)|set(fibres.data.materials)
        for m in mats:
            if not m or not m.node_tree:continue
            for node in m.node_tree.nodes:
                if node.type=='VALTORGB':
                    for e in node.color_ramp.elements:
                        c=np.array(e.color[:3]);e.color=(*np.clip(c*[1.8,1.5,1.25],0,1),1.)
    if return_assets:return rig,body,q,report,{'visible':visible,'head':head,'keys':keys,'eyes':eyes,'brows':brows,'oral':oral,'collar':collar,'tunic':tunic,'cloth_keys':cloth_keys if fitted_cloth else None}
    return rig,body,q,report

def evaluate(body,rig,q):
    base=np.linalg.norm(q[EDGES[:,1]]-q[EDGES[:,0]],axis=1)
    sub=body.modifiers[-1];sub.show_viewport=False
    result=[]
    for act,fn,duration in [('walk',walk,1.18),('turn',K.turn,2.),('sit',K.sit,2.),('cup',calibrated_cup,4.)]:
        for t in np.linspace(0,duration,13):
            state=fn(float(t));pose_rig(rig,*state[:2]);bpy.context.view_layer.update()
            dg=bpy.context.evaluated_depsgraph_get();ev=body.evaluated_get(dg);me=ev.to_mesh()
            x=np.empty(len(me.vertices)*3,dtype=np.float32);me.vertices.foreach_get('co',x);x=x.reshape(-1,3);ev.to_mesh_clear()
            assert x.shape==q.shape and np.isfinite(x).all()
            ratio=np.linalg.norm(x[EDGES[:,1]]-x[EDGES[:,0]],axis=1)/np.maximum(base,1e-8)
            result.append(dict(action=act,t=float(t),extreme_edges=int(np.sum((ratio<.2)|(ratio>3))),
                p01=float(np.percentile(ratio,1)),p99=float(np.percentile(ratio,99)),maximum=float(ratio.max())))
    sub.show_viewport=True
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--mode',choices=['stills','walk','cup'],default='stills')
    p.add_argument('--width',type=int,default=360);p.add_argument('--height',type=int,default=640);p.add_argument('--samples',type=int,default=8)
    p.add_argument('--fps',type=int,default=30);p.add_argument('--seconds',type=float,default=1.18)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    scene,cam,table,chair,cup=scene_setup(args.width,args.height,args.samples,True,True);hide(table+chair+[cup],True)
    # Full-body room lighting uses original large soft lights.
    scene.view_settings.exposure=-.18
    # Frame all three views against the room rather than the void beside its wall.
    scene.world.color=(.13,.13,.13)
    rig,body,q,report=setup()
    tests=evaluate(body,rig,q)
    (out/'body-qa.json').write_text(json.dumps({'rest_repair':report,'poses':len(tests),'pose_tests':tests,'maximum_extreme_edges':max(x['extreme_edges'] for x in tests),'limitations':'Layered garment prototype, no fabric dynamics or contact/collision certification. Pose test measures mesh deformation only.'},indent=2))
    assert report['after_extreme']==0, 'rest edge repair regression'
    assert len(tests)==52 and max(x['extreme_edges'] for x in tests if x['action']=='walk')==0, 'walk mesh regression'
    assert max(x['extreme_edges'] for x in tests if x['action']=='turn')<=10, 'turn roll regression'
    if args.mode=='stills':
        shots=[('front',K.make_pose(),(.4,-3.9,1.12),(0,-.01,.92),56),
               ('side',walk(.43), (3.4,-2.15,1.12),(0,-.2,.92),56),
               ('hand',calibrated_cup(1.85),(-.95,-1.45,1.53),(-.35,-.35,1.22),66)]
        for name,pose,loc,look,lens in shots:
            hide([cup],name!='hand')
            if name=='hand':cup.location=pose[3]
            pose_rig(rig,*pose[:2]);bpy.context.view_layer.update();camera(cam,loc,look,lens)
            scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
    elif args.mode=='cup':
        hide(table+[cup],False)
        scene.render.fps=args.fps
        for f in range(math.ceil(args.seconds*args.fps)):
            t=f/args.fps;state=calibrated_cup(t);cup.location=state[3]
            pose_rig(rig,*state[:2]);camera(cam,(-.85,-2.75,1.62),(-.15,-.18,1.13),49)
            bpy.context.view_layer.update();scene.render.filepath=str(out/f'{f:05d}.png');bpy.ops.render.render(write_still=True)
    else:
        scene.render.fps=args.fps
        for f in range(math.ceil(args.seconds*args.fps)):
            t=f/args.fps;state=walk(t);pose_rig(rig,*state[:2]);root=state[0]['pelvis'][0]
            camera(cam,(3.1,root[1]-2.6,1.20),(root[0],root[1],.93),56)
            bpy.context.view_layer.update();scene.render.filepath=str(out/f'{f:05d}.png');bpy.ops.render.render(write_still=True)
if __name__=='__main__':main()
