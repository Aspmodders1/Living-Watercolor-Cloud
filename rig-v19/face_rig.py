"""Continuous facial mesh with a real mouth opening, keyed skin and lips,
3D eye/lid geometry and expression independent from Hindi viseme timing."""
import math
import numpy as np
from mathutils import Vector
from rig_mesh import mesh,rigid,sphere,tube
PI=math.pi;Z=1.755
ZS=[-.199,-.183,-.167,-.152,-.137,-.122,-.108,-.095,-.082,-.070,-.058,-.045,-.031,-.016,0,.017,.034,.051,.069,.087,.105,.123,.141,.159,.177,.192,.204,.213]
# sculpted cross sections, width/depth. Larger cheeks, tapered chin.
ZP=[-.199,-.183,-.155,-.12,-.075,-.03,.025,.075,.12,.16,.192,.213]
WP=[.019,.063,.10,.126,.151,.156,.157,.151,.14,.115,.071,.008]
DP=[.025,.066,.092,.109,.122,.127,.126,.125,.116,.095,.061,.010]
def G(x,z,cx,cz,sx,sz):return math.exp(-((x-cx)/sx)**2-((z-cz)/sz)**2)
def surface(theta,z,art=False):
    w=np.interp(z,ZP,WP);d=np.interp(z,ZP,DP)
    x=w*math.sin(theta);y=-d*math.cos(theta);front=max(0,math.cos(theta))**5
    # Nose forms from head surface (not a separate pasted object).
    bump=.035*G(x,z,0,-.032,.027,.032)+.018*G(x,z,0,.011,.019,.05)
    bump+=.014*(G(x,z,.023,-.043,.017,.017)+G(x,z,-.023,-.043,.017,.017))
    bump+=.009*(G(x,z,.096,-.034,.047,.043)+G(x,z,-.096,-.034,.047,.043))
    bump-=(.012 if art else .021)*(G(x,z,.067,.028,.047,.027)+G(x,z,-.067,.028,.047,.027))
    bump+=.008*(G(x,z,.068,.066,.056,.019)+G(x,z,-.068,.066,.056,.019))
    return np.array([x,y-front*bump,Z+z])
def eye_patch(name,ec,radius,offset,mat,rig):
    from profile_v22 import eye_patch_points
    N=48;R=5
    verts=[ec.copy()];faces=[]
    for k in range(1,R+1):
        for j in range(N):
            a=2*PI*j/N
            verts.append(ec+np.array([radius*k/R*math.cos(a),0.,radius*k/R*math.sin(a)]))
    for j in range(N):faces.append((0,1+j,1+(j+1)%N))
    for k in range(R-1):
        a=1+k*N;b=a+N
        for j in range(N):faces.append((a+j,b+j,b+(j+1)%N,a+(j+1)%N))
    return rigid(mesh(name,eye_patch_points(verts,ec,offset=offset),faces,[mat]),rig,'head')

def make_face(name,rig,m,art=False,cinema=False):
    N=96;off=7;lo=7;hi=11 # hole from z=-.095 to -.045, theta ±26.25 degrees
    vs=[];fs=[];mi=[];eye_regions=[(14,18,36,46,-1),(14,18,50,60,1)]
    for z in ZS:
        for j in range(N):
            q=surface((j-N//2)*2*PI/N,z,art)
            if art and q[1]<0:
                # Keep skin outside the eyeball around the inner/outer lid
                # edges. Otherwise shrinking the aperture can expose sclera
                # through adjacent skin.
                for side in (-1,1):
                    ec=np.array([side*.066,-.105,Z+.027])
                    inside=1-((q[0]-ec[0])/.036)**2-((q[2]-ec[2])/.024)**2
                    if inside>0:
                        q[1]=min(q[1],ec[1]-.031*math.sqrt(inside)-.003)
            vs.append(q)
    for i in range(len(ZS)-1):
        for j in range(N):
            if lo<=i<hi and N//2-off<=j<N//2+off:continue
            if any(elo<=i<ehi and el<=j<er for elo,ehi,el,er,sign in eye_regions):continue
            fs.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j));mi.append(0)
    fs.extend([tuple(reversed(range(N))),tuple((len(ZS)-1)*N+j for j in range(N))]);mi.extend([0,0])
    # Ordered rectangular boundary; replacement skin blends toward anatomical lip rings.
    l=N//2-off;r=N//2+off
    boundary=[lo*N+j for j in range(l,r+1)]+[i*N+r for i in range(lo+1,hi+1)]+[hi*N+j for j in range(r-1,l-1,-1)]+[i*N+l for i in range(hi-1,lo,-1)]
    bc=len(boundary);angles=[];center=Z-.074
    for ix in boundary:
        x,y,z=vs[ix];angles.append(math.atan2((z-center)/.025,x/.065))
    rings=[boundary];lip_indices={};prev=boundary
    for layer in range(4):
        ids=[]
        for n,(ix,a) in enumerate(zip(boundary,angles)):
            x0,y0,z0=vs[ix];c,s=math.cos(a),math.sin(a)
            if layer==0:
                x=.053*c;z=center+(.020 if s>0 else .017)*s;y=-.143+.020*c*c
                q=.60*np.array([x,y,z])+.40*np.array([x0,y0,z0])
            elif layer==1:
                x=.047*c;z=center+(.011 if s>0 else .014)*s;z+=(.0034 if cinema else .0025)*max(0,s)*math.cos(c*2*PI);y=-.140+.019*c*c
                q=np.array([x,y,z])
            elif layer==2:
                x=.043*c;z=center+.0015*s;y=-.143+.020*c*c
                q=np.array([x,y,z])
            else:
                x=.040*c;z=center+.003*s;y=-.116+.010*c*c
                q=np.array([x,y,z])
            ids.append(len(vs));vs.append(q);lip_indices[ids[-1]]=(layer,a)
        for j in range(bc):
            fs.append((prev[j],prev[(j+1)%bc],ids[(j+1)%bc],ids[j]));mi.append([0,0,0,2][layer])
        prev=ids
    fs.append(tuple(reversed(prev)));mi.append(2)
    # Eye apertures: same connected facial topology as cheek, brow and nose.
    # The two movable eyelid edges are part of this skinned head mesh.
    eye_indices={}
    def orb_edge(ec,a,opening):
        c,s=math.cos(a),math.sin(a);x=ec[0]+(.032 if art else .039)*c;z=ec[2]+(((.0125 if s>0 else .0105) if cinema else (.0145 if s>0 else .0115)) if art else (.019 if s>0 else .015))*s*opening
        dx=(x-ec[0])/(.036 if art else .041);dz=(z-ec[2])/(.024 if art else .027)
        y=ec[1]-(.031 if art else .033)*math.sqrt(max(.006,1-dx*dx-dz*dz))-.0035
        return np.array([x,y,z])
    for elo,ehi,el,er,sign in eye_regions:
        ec=np.array([sign*.066,-.105,Z+.027])
        boundary=[elo*N+j for j in range(el,er+1)]+[i*N+er for i in range(elo+1,ehi+1)]+[ehi*N+j for j in range(er-1,el-1,-1)]+[i*N+el for i in range(ehi-1,elo,-1)]
        angles=[math.atan2((vs[ix][2]-ec[2])/.037,(vs[ix][0]-ec[0])/.050) for ix in boundary];prev=boundary
        for g in (.35,.69,1.):
            ids=[]
            for ix,a in zip(boundary,angles):
                outer=np.asarray(vs[ix]);inner=orb_edge(ec,a,1.)
                q=(1-g)*outer+g*inner
                inside=1-((q[0]-ec[0])/(.036 if art else .041))**2-((q[2]-ec[2])/(.024 if art else .027))**2
                if inside>0:q[1]=min(q[1],ec[1]-(.031 if art else .033)*math.sqrt(inside)-.0035)
                ids.append(len(vs));vs.append(q);eye_indices[ids[-1]]=(ec,a,g)
            for j in range(len(boundary)):
                fs.append((prev[j],prev[(j+1)%len(boundary)],ids[(j+1)%len(boundary)],ids[j]));mi.append(0)
            prev=ids
    # Remove unused original vertices inside opening, to avoid loose geometry.
    unused=set(range(len(vs)))-{i for f in fs for i in f}
    remap={i:j for j,i in enumerate(i for i in range(len(vs)) if i not in unused)}
    verts=[v for i,v in enumerate(vs) if i in remap];faces=[tuple(remap[i] for i in f) for f in fs]
    li={remap[i]:p for i,p in lip_indices.items()};ei={remap[i]:p for i,p in eye_indices.items()}
    # Vertex pigment is attached to deforming skin. It does not introduce a
    # face-photo or mouth patch; the renderer shades the actual surface.
    skin=m['skin'].copy();skin.name=name+' painted face pigment'
    if art:
        for node in skin.node_tree.nodes:
            if node.bl_idname=='ShaderNodeBump':node.inputs['Distance'].default_value=.003;node.inputs['Strength'].default_value=.10
    attr=skin.node_tree.nodes.new('ShaderNodeVertexColor');attr.layer_name='pigment'
    bsdf=skin.node_tree.nodes.get('Principled BSDF')
    skin.node_tree.links.new(attr.outputs['Color'],bsdf.inputs['Base Color'])
    ob=mesh(name+' continuous head and lips',verts,faces,[skin,m['lip'],m['mouth']],mi);rigid(ob,rig,'head')
    colors=ob.data.color_attributes.new(name='pigment',type='FLOAT_COLOR',domain='POINT')
    for i,p in enumerate(verts):
        x,y,z=p;zz=z-Z;front=max(0,min(1,-y/.10))
        cheek=front*(G(x,zz,.095,-.024,.043,.036)+G(x,zz,-.095,-.024,.043,.036))
        warmth=front*G(x,zz,0,-.030,.031,.024)
        tint=np.array(m['skin'].diffuse_color[:3]) + cheek*np.array([.083,-.035,-.020])+warmth*np.array([.053,-.021,-.012])
        if i in li:
            level,_=li[i];w=[.08,.53,.78,.90][level]
            tint=(1-w)*tint+w*np.array([.30,.111,.084] if cinema else [.37,.102,.075])
        if i in ei:
            ec,a,g=ei[i];w=g*g*max(0,math.sin(a))*.15
            tint=(1-w)*tint+w*np.array([.22,.074,.045])
        grain=.97+.03*math.sin(690*x+38*z)*math.cos(530*z+32*y)
        colors.data[i].color=(*np.clip(tint*grain,0,1),1)
    ob.shape_key_add(name='Basis')
    keys={}
    for key in ['jaw','smile','sad','round','wide','press','brow','cheek','fear','blink','eye_wide','squint']+(['inner_brow','brow_asym'] if cinema else []):
        sk=ob.shape_key_add(name=key);keys[key]=sk;sk.slider_min=0;sk.slider_max=1
        for i,p in enumerate(verts):
            x,y,z=np.asarray(p);zz=z-Z;front=max(0,min(1,-y/.085))
            fx=front*math.exp(-((x)/.112)**4);mouth=fx*math.exp(-((zz+.075)/.051)**2)
            jaw=front*max(0,min(1,(-zz-.055)/.11))
            # each delta is continuous in adjacent skin; mouth aperture changes in
            # same topology, no overlays. Lower lip and jaw carry greater motion.
            dx=dy=dz=0.
            if key=='jaw':dz=-.031*jaw;dy=.008*jaw
            if key=='smile':dz=.010*mouth*(abs(x)/.055)**1.5;dx=.10*x*mouth
            if key=='sad':dz=-.012*mouth*(abs(x)/.055)**1.4;dx=-.045*x*mouth
            if key=='round':dx=-.32*x*mouth;dy=-.011*mouth
            if key=='wide':dx=.17*x*mouth
            if key=='press':dz=(center-z)*.35*mouth
            if key=='brow':dz=.012*front*(G(x,zz,.065,.061,.055,.025)+G(x,zz,-.065,.061,.055,.025))
            if key=='inner_brow':dz=.006*front*(G(x,zz,.032,.063,.029,.018)+G(x,zz,-.032,.063,.029,.018))
            if key=='brow_asym':dz=.008*front*(G(x,zz,.067,.063,.050,.020)-G(x,zz,-.067,.063,.050,.020))
            if key=='cheek':dy=-.010*front*(G(x,zz,.097,-.035,.046,.04)+G(x,zz,-.097,-.035,.046,.04))
            if key=='fear':dz=-.005*mouth*(abs(x)/.055)**1.5;dx=.08*x*mouth
            if i in li:
                layer,a=li[i];s=math.sin(a);c=math.cos(a);w=[.56,.9,1,1][layer]
                if key=='jaw':dz=-.020*max(0,-s)*w+.005*max(0,s)*w;dy=.002*w
                if key=='smile':dz=.010*c*c*w+.001;dx=.12*x*w
                if key=='sad':dz=-.012*c*c*w
                if key=='round':dx=-.36*x*w;dz+=.012*s*w if layer>=2 else .005*s*w;dy=-.007*w
                if key=='press':dz=(center-z)*.9*w
                if key=='wide':dx=.18*x*w;dz=.003*s*w
            if i in ei and key in ('blink','eye_wide','squint'):
                ec,a,g=ei[i];new=orb_edge(ec,a,{'blink':.005,'eye_wide':1.26,'squint':.63}[key]);old=orb_edge(ec,a,1.);dx,dy,dz=(new-old)*g
                if cinema:
                    # Project moving lid skin outside the sclera again after
                    # deformation. Linear interpolation alone can penetrate
                    # the curved globe and reveal white slivers on a blink.
                    inside=1-((x+dx-ec[0])/.036)**2-((z+dz-ec[2])/.024)**2
                    if inside>0:
                        clearance=.0055 if key=='blink' else .004
                        dy=min(dy,ec[1]-.031*math.sqrt(inside)-clearance-y)
            sk.data[i].co=(x+dx,y+dy,z+dz)
    # Interior tooth row and tongue are real geometry behind the mesh hole.
    teeth=[]
    for j in range(6):
        x=(j-2.5)*.0125;teeth.append(sphere(name+' upper tooth', (x,-.119+abs(x)*.14,center+.005),(.0064,.006,.005),m['teeth'],rig,'head',16,10))
    tongue=sphere(name+' tongue',(0,-.119,center-.018),(.032,.013,.008),m['tongue'],rig,'head',24,14)
    # Sculpted eyes. Eye parts use rigid head constraint; controlled iris surface
    # geometry updates in three dimensions (not flat PNG cutouts).
    eyes=[];brows=[];lids=[]
    for s in (-1,1):
        ec=np.array([s*.066,-.105,Z+.027]);rad=np.array([.036,.031,.024] if art else [.041,.033,.027])
        scl=sphere(name+' sclera',ec,rad,m['white'],rig,'head')
        if cinema:
            iris=eye_patch(name+' iris',ec,.014,.00055,m['iris'],rig)
            pupil=eye_patch(name+' pupil',ec,.0067,.0009,m['pupil'],rig)
        else:
            iris=sphere(name+' iris',ec+np.array([0,(-.030 if cinema else (-.029 if art else -.031)),0]),((.014 if cinema else (.0165 if art else .016)),(.0028 if cinema else .005),(.014 if cinema else (.0165 if art else .016))),m['iris'],rig,'head',24,16)
            pupil=sphere(name+' pupil',ec+np.array([0,(-.033 if art else -.035),0]),((.0067 if cinema else (.0085 if art else .0075)),(.0018 if cinema else .003),(.0067 if cinema else (.0085 if art else .0075))),m['pupil'],rig,'head',24,16)
        # Save base coordinates for iris/pupil gaze deformation.
        eyes.append((ec,iris,pupil,np.array([v.co[:] for v in iris.data.vertices]),np.array([v.co[:] for v in pupil.data.vertices])))
        pts=[]
        for j in range(25):
            u=j/24;px=s*.066+(u-.5)*.082;z=Z+.075+.014*math.sin(PI*u)+s*(u-.5)*.008
            ww=float(np.interp(z-Z,ZP,WP));y=surface(math.asin(float(np.clip(px/ww,-.997,.997))),z-Z,art)[1]-.004;pts.append(np.array([px,y,z]))
        brow=tube(name+' brow',pts,[(.0015+.0023*math.sin(PI*i/24)**.65 if art else .002+.003*math.sin(PI*i/24)**.65) for i in range(25)],m['hair'],rig,'head')
        brows.append((brow,np.array([v.co[:] for v in brow.data.vertices]),s))
    # Ears, nostrils and subtle bindi; jewelry is true 3D geometry.
    for s in (-1,1):
        sphere(name+' ear',(s*.152,-.001,Z-.001),(.023,.031,.050),m['skin'],rig,'head',24,16)
        sphere(name+' earring',(s*.162,-.019,Z-.058),(.013,.013,.021),m['gold'],rig,'head',20,14)
        sphere(name+' nostril',(s*.021,-.154,Z-.047),((.006 if art else .009),(.002 if art else .003),(.0025 if art else .004)),m['lip'],rig,'head',16,10)
    sphere(name+' bindi',(0,-.135,Z+.067),((.008 if art else .010),.004,(.008 if art else .010)),m['bindi'],rig,'head',20,12)
    return {'ob':ob,'keys':keys,'eyes':eyes,'lids':lids,'brows':brows,'tongue':tongue,'tongue_basis':np.array([v.co[:] for v in tongue.data.vertices]),'lid_indices':[(i,(-1 if ec[0]<0 else 1)) for i,(ec,a,g) in ei.items() if g==1.],'eye_ring_indices':[(i,tuple(ec)) for i,(ec,a,g) in ei.items()]}
def make_hair(name,rig,m,variant=0):
    # Sculpted continuous cap with a natural irregular side-part, higher in
    # front than at the rear, plus layered locks. No painted transparency.
    N=96;K=25;vs=[];fs=[]
    for i in range(K+1):
        u=i/K
        for j in range(N):
            a=2*PI*j/N;front=max(0,math.cos(a));edge=1.98- .13*front**2
            z=Z+.23-(Z+.23-(edge-.29*(1-front)))*u
            theta=.03+(1.47-.49*front+.68*max(0,-math.cos(a)))*u
            width=.169*math.sin(theta);depth=.148*math.sin(theta)
            wave=1+.023*math.cos(12*a+u*8)
            # ellipsoid cap anchored over skull, back extends over nape
            xx=width*math.sin(a)*wave;yy=-depth*math.cos(a)*wave+.012
            zz=Z+.224*math.cos(theta)-.006*u
            vs.append((xx,yy,zz))
    for i in range(K):
        for j in range(N):fs.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j))
    rigid(mesh(name+' hair cap',vs,fs,[m['hair']]),rig,'head')
    # Side-swept locks follow scalp and temple; sculpted volume and taper.
    for s in (-1,1):
        for j in range(10):
            a=j/9;pts=[]
            for i in range(36):
                u=i/35;x=.014+s*(.010+.14*math.sin(u*PI*(.48 if s==1 else .43)))+(a-.5)*.019
                z=Z+.209-(.145 if s==1 else .172)*u*u-.018*a
                y=-.098-.038*math.sin(PI*u)+.08*u**3+(.035*(a-.5))
                pts.append((x,y,z))
            tube(name+' swept lock',pts,[.004+.013*math.sin(PI*i/35)**.60 for i in range(36)],m['hairhigh'] if j%4==0 else m['hair'],rig,'head')
        # Side locks tuck behind ears, tapering into the nape.
        for j in range(4):
            pts=[(s*(.147+.012*math.sin(PI*i/29)), -.003+.014*j+.025*(i/29),Z+.108-.202*i/29) for i in range(30)]
            tube(name+' side lock',pts,[.009+.008*math.sin(PI*i/29) for i in range(30)],m['hair'],rig,'head')
    bz=Z+(.052 if variant==1 else -.052);by=.142
    sphere(name+' sculpted bun',(0,by,bz),(.092,.087,.089),m['hair'],rig,'head')
    for j in range(7):
        a=j*2*PI/7;pts=[(.081*math.sin(a+i*.15),by+.056*math.sin(PI*i/30),bz+.079*math.cos(a+i*.15)) for i in range(31)]
        tube(name+' bun lock',pts,.008,m['hairhigh'] if j%3==0 else m['hair'],rig,'head')
def set_face(f,shape=(0.,0.,0.),emotion='calm',t=0.,gaze=(0.,0.),blink=None,closure=None,teeth=.0,tongue=.0,nuance=(0.,0.)):
    # shape tuple from existing phoneme track: open, round, wide (adapter
    # normalizes independently). Emotion has its own channels.
    op,rd,wd=map(lambda x:float(np.clip(x,0,1)),shape)
    seal=float(np.clip(1-op*5-rd*2 if closure is None else closure,0,1));op*=1-seal;rd*=1-seal
    emo={'calm':(.0,.0,.05,.04,.0),'happy':(.76,0,.35,.60,0),'excited':(.65,0,.62,.5,.12),'worried':(0,.46,.55,.07,.36),'fear':(0,.20,.86,.03,.86),'sad':(0,.76,.16,.05,.15),'angry':(0,.28,.05,.15,.22),'surprised':(0,.0,.95,.05,.78)}
    if isinstance(emotion,(tuple,list,np.ndarray)):
        if len(emotion)!=5 or not np.all(np.isfinite(emotion)):raise ValueError('invalid emotion channels')
        sm,sa,br,ch,fe=map(lambda x:float(np.clip(x,0,1)),emotion)
    else:sm,sa,br,ch,fe=emo.get(emotion,emo['calm'])
    vals={'jaw':op,'round':rd,'wide':wd,'press':seal,'smile':sm*(1-rd*.65),'sad':sa,'brow':br,'cheek':ch,'fear':fe}
    for k,val in vals.items():f['keys'][k].value=float(np.clip(val,0,1))
    if blink is None:
        # Smooth 135 ms closure/reopen, irregular offsets by phase.
        dt=min(abs(t-x) for x in (-1.,1.76,4.63,8.09,12.08,17.14,22.30,27.23,35.4,44.3,55.7,66.1))
        blink=math.exp(-(dt/.057)**2)
    # Tongue articulation is a true volumetric surface inside the lips.
    arr=f['tongue_basis'].copy();arr[:,2]+=.010*tongue-.009*op;arr[:,1]-=.009*tongue
    mapper=f.get('profile_map',lambda x:x)
    f['tongue'].data.vertices.foreach_set('co',mapper(arr).astype(np.float32).ravel());f['tongue'].data.update()
    eye_open=(1+.22*fe-.12*sm)*max(.015,1-blink)
    gx,gz=gaze;gx=float(np.clip(gx,-.010,.010));gz=float(np.clip(gz,-.006,.006))
    for ec,iris,pupil,iv,pv in f['eyes']:
        # Curvature follows ellipsoid rather than sliding decal in screen space.
        yoff=.024*((gx/.041)**2+(gz/.027)**2)
        for ob,arr in [(iris,iv),(pupil,pv)]:
            if f.get('cinema_v22',False):
                from profile_v22 import eye_patch_points
                co=eye_patch_points(arr,ec,(gx,gz),.00055 if ob==iris else .0009)
            else:co=arr+np.array([gx,yoff,gz])
            ob.data.vertices.foreach_set('co',mapper(co).astype(np.float32).reshape(-1));ob.data.update()
    f['keys']['blink'].value=float(np.clip(blink,0,1))
    f['keys']['eye_wide'].value=float(np.clip(fe*(1-blink),0,1))
    f['keys']['squint'].value=float(np.clip(sm*.43*(1-blink),0,1))
    asym,inner=nuance
    if 'inner_brow' in f['keys']:
        f['keys']['inner_brow'].value=float(np.clip(inner,0,1))
        f['keys']['brow_asym'].slider_min=-1.
        f['keys']['brow_asym'].value=float(np.clip(asym,-1,1))
    for ob,arr,s in f['brows']:
        q=arr.copy();u=np.clip((q[:,0]-s*.066)/.046,-1,1)
        q[:,2]+=.010*br+.009*sa*(-s*u)+.007*fe
        if 'inner_brow' in f['keys']:q[:,2]+=.008*asym*s+.006*inner*np.exp(-((q[:,0]-s*.032)/.035)**2)
        ob.data.vertices.foreach_set('co',mapper(q).astype(np.float32).ravel());ob.data.update()

