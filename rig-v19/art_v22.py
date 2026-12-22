"""V22 cinematic typography-free original character and set pass."""
import bpy, math
import numpy as np
from profile_v22 import profile_points,neck_points
from kinematics import REST,unit

def _map_mesh(ob,mapper):
    # Map every shape key and base, preserving skin weights and topology.
    if ob.data.shape_keys:
        for key in ob.data.shape_keys.key_blocks:
            a=np.array([p.co[:] for p in key.data])
            key.data.foreach_set('co',mapper(a).astype(np.float32).ravel())
        base=np.array([p.co[:] for p in ob.data.shape_keys.key_blocks[0].data])
        ob.data.vertices.foreach_set('co',base.astype(np.float32).ravel())
    else:
        a=np.array([p.co[:] for p in ob.data.vertices])
        ob.data.vertices.foreach_set('co',mapper(a).astype(np.float32).ravel())
    ob.data.update()

def sculpt_character(name,face,objects):
    mapped=[]
    for ob in objects:
        if ob.type!='MESH':continue
        groups={g.name for g in ob.vertex_groups}
        if groups=={'head'}:
            _map_mesh(ob,profile_points);mapped.append(ob)
        elif ob.name==name+' neck':
            _map_mesh(ob,neck_points)
        elif ob.name in (name+' sleeve.L',name+' sleeve.R'):
            side=ob.name[-1];a,b=REST['upper_arm.'+side];axis=unit(b-a)
            def taper(points):
                ray=points-a;along=(ray@axis)[:,None];rad=ray-along*axis
                # Keep lower sleeve piping exactly at the existing radius.
                t=along[:,0];fall=np.clip((.145-t)/.145,0,1);fall=fall*fall*(3-2*fall)
                return a+along*axis+rad*(1-.13*fall[:,None])
            _map_mesh(ob,taper)
    face['profile_map']=profile_points
    face['mapped_head_parts']=mapped
    face['cinema_v22']=True
    return face

def material_refinement(m):
    # Lower wet-plastic glare, muted warm teeth and sclera, subtle fabric.
    for key,rough,spec in [('skin',.77,.24),('lip',.72,.27),('white',.50,.27),('iris',.43,.29),('pupil',.35,.28),('hair',.83,.24),('hairhigh',.82,.25)]:
        p=m[key].node_tree.nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=rough
        if 'Specular IOR Level' in p.inputs:p.inputs['Specular IOR Level'].default_value=spec
    p=m['skin'].node_tree.nodes.get('Principled BSDF')
    if 'Subsurface Weight' in p.inputs:p.inputs['Subsurface Weight'].default_value=.035
    if 'Subsurface Scale' in p.inputs:p.inputs['Subsurface Scale'].default_value=.014
    for key,col in [('white',(.65,.60,.51)),('teeth',(.64,.57,.46)),('mouth',(.065,.018,.018)),('lip',(.35,.12,.093))]:
        mat=m[key];mat.diffuse_color=(*col,1)
        p=mat.node_tree.nodes.get('Principled BSDF')
        for link in list(p.inputs['Base Color'].links):mat.node_tree.links.remove(link)
        p.inputs['Base Color'].default_value=(*col,1.)

def set_refinement(scene):
    # Two-scale plaster, muted dusty shadows; real set shading, no face overlay.
    wall=bpy.data.materials.get('ochre lime plaster')
    if wall:
        n=wall.node_tree.nodes;l=wall.node_tree.links;p=n.get('Principled BSDF')
        tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=5.8;tex.inputs['Detail'].default_value=3.
        ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.18;ramp.color_ramp.elements[0].color=(.16,.105,.071,1)
        ramp.color_ramp.elements[1].position=.86;ramp.color_ramp.elements[1].color=(.39,.30,.20,1)
        l.new(tex.outputs['Fac'],ramp.inputs['Fac']);l.new(ramp.outputs['Color'],p.inputs['Base Color'])
        # softer relief instead of obvious grain.
        for b in n:
            if b.bl_idname=='ShaderNodeBump':b.inputs['Strength'].default_value=.07
    for name,energy,color in [('warm window key',520,(1.,.84,.66)),('cool fill',150,(.72,.83,1)),('rear rim',250,(1,.74,.46))]:
        o=bpy.data.objects.get(name)
        if o:o.data.energy=energy;o.data.color=color
    # Dim window blue toward night; keep the light source genuinely 3D.
    for pane in (m for m in bpy.data.materials if m.name.startswith('blue dusk pane')):
        p=pane.node_tree.nodes.get('Principled BSDF')
        n=pane.node_tree.nodes;l=pane.node_tree.links
        tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=2.8;tex.inputs['Detail'].default_value=1.
        ramp=n.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color=(.035,.075,.13,1)
        ramp.color_ramp.elements[1].color=(.15,.28,.33,1)
        l.new(tex.outputs['Fac'],ramp.inputs['Fac']);l.new(ramp.outputs['Color'],p.inputs['Base Color'])
        if 'Emission Color' in p.inputs:
            p.inputs['Emission Color'].default_value=(.09,.18,.26,1)
            p.inputs['Emission Strength'].default_value=.12
    scene.world.color=(.085,.085,.085)
