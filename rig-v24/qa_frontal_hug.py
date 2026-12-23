"""Frontal hug: measurements for all four hands and continuous clothes panels.
Also checks selected separate head, collar and shoe meshes for cross-character
overlap. No self-collision, hair/eye meshes or continuous-time certification.
"""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa_visible_embrace import *
import frontal_hug as F

def hand_groups(ob):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    active=set(i for p in m.polygons for i in p.vertices)
    g={x.index:x.name for x in ob.vertex_groups};ret=[]
    for side in ('L','R'):
        names={k for k,n in g.items() if n.endswith('.'+side) and n.startswith(('hand.','index.','middle.','ring.','little.','thumb.'))}
        ret.append(np.array([i for i in active if sum(x.weight for x in m.vertices[i].groups if x.group in names)>.5],int))
    ev.to_mesh_clear()
    return ret

class Audit:
    def __init__(self):
        self.pair=characters(True);self.ids=None;self.hands=None
        self.extras=[]
        for rig,_,_,_,assets in self.pair:
            shoes=[ob for ob in bpy.data.objects if ob.name.startswith('Fitted shoe ') and any(m.type=='ARMATURE' and m.object==rig for m in ob.modifiers)]
            self.extras.append([assets['head'],assets['collar'],*shoes])
    def measure(self,t,params=F.DEFAULT,extra=False):
        st,u=F.pose(t,params=params)
        v=(F.pose(min(t+.02,F.DURATION),params=params)[1]-F.pose(max(t-.02,0),params=params)[1])/.04
        animate(self.pair,st,t,F.DURATION,u,v);bpy.context.view_layer.update()
        data=[snapshot(q[4]['visible'],self.ids is None) for q in self.pair]
        if self.ids is None:
            self.ids=[x[2] for x in data];self.hands=[hand_groups(q[4]['visible']) for q in self.pair]
        trees=[BVHTree.FromPolygons(a.tolist(),f,all_triangles=False) for a,f,_ in data]
        d=[gaps(data[k][0],data[1-k][0],trees[1-k],self.ids[k]['all']) for k in (0,1)]
        m={g:summary([v[ix[g]] for v,ix in zip(d,self.ids)]) for g in self.ids[0]}
        hands=[summary([d[k][ix]]) for k in (0,1) for ix in self.hands[k]]
        ov=len(trees[0].overlap(trees[1]))
        ext={}
        if extra:
            items=[]
            for k in (0,1):
                row=[('panel',data[k][0],trees[k])]
                for ob in self.extras[k]:
                    # use render subdivision level for separate pieces
                    for mod in ob.modifiers:
                        if mod.type=='SUBSURF':mod.levels=mod.render_levels
                    a,f,_=snapshot(ob,False);row.append((ob.name,a,BVHTree.FromPolygons(a.tolist(),f,all_triangles=False)))
                items.append(row)
            for na,a,ta in items[0]:
                for nb,b,tb in items[1]:
                    if na==nb=='panel':continue
                    if np.any(a.min(0)>b.max(0)) or np.any(b.min(0)>a.max(0)):continue
                    hits=len(ta.overlap(tb))
                    if hits:ext[na+' vs '+nb]=hits
        return {'t':float(t),'progress':u,**m,'hands':hands,'overlap_face_pairs':ov,'extra_overlap_pairs':ext},d,st
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--fps',type=float,default=30);p.add_argument('--params',nargs='+',type=float,default=F.DEFAULT);p.add_argument('--extras',action='store_true');p.add_argument('--verify',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    qa=Audit();rows=[];last=None;slide=0.
    for i,t in enumerate(np.linspace(0,F.DURATION,round(F.DURATION*a.fps)+1)):
        m,_,st=qa.measure(float(t),a.params,a.extras);rows.append(m)
        if last:
            for old,new in zip(last,st):
                for side in ('L','R'):
                    if old[2][side]['planted'] and new[2][side]['planted']:
                        slide=max(slide,float(np.linalg.norm(old[2][side]['ankle']-new[2][side]['ankle'])))
        last=st
        if i%max(1,round(a.fps/3))==0:
            print(i,round(m['progress'],3),m['all']['penetrations_over_2mm'],m['overlap_face_pairs'],[h['near_contact_vertices'] for h in m['hands']],m['extra_overlap_pairs'],flush=True)
    out={'params':list(a.params),'poses':len(rows),'vertex_frames_over_2mm':sum(x['all']['penetrations_over_2mm'] for x in rows),'worst_gap_mm':min(x['all']['minimum_gap_mm'] for x in rows),'panel_overlap_pairs':sum(x['overlap_face_pairs'] for x in rows),'extra_overlap_pairs':sum(sum(x['extra_overlap_pairs'].values()) for x in rows),'held_min_hand_near':[min(x['hands'][k]['near_contact_vertices'] for x in rows if x['progress']>.999) for k in range(4)],'max_planted_ankle_slide_mm':1000*slide,'frames':rows,'limits':'Sampled actual visible skin/clothing, cross-character overlap. Optional selected head/collar/shoe pieces; hair, eyes, self collision and continuous time not included.'}
    Path(a.out).write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k!='frames'},flush=True)
    if a.verify:
        assert a.extras and out['poses']==157 and out['vertex_frames_over_2mm']==0
        assert out['panel_overlap_pairs']==0 and out['extra_overlap_pairs']==0
        assert min(out['held_min_hand_near'])>=15 and out['max_planted_ankle_slide_mm']<1
if __name__=='__main__':main()
