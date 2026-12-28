import bpy as B, json, math
from pathlib import Path
from mathutils import Vector
base=Path(__file__).resolve().parent
report={}
for name,(n,axes,shape,length) in {'ApexR':(9,8,6,4.52),'TerraX':(10,9,6,5.05),'AtlasD':(11,8,7,6.87),'Raven900':(6,3,5,2.1)}.items():
    folder=base/name
    result=report[name]={}
    assert 'FINISHED' in B.ops.wm.open_mainfile(filepath=str(folder/(name+'.blend')))
    assert len([o for o in B.context.scene.objects if o.type=='MESH' and o.visible_get()])>=n
    last=10**8
    for mode in ['LOD0','LOD1','LOD2','Collision']:
        B.ops.wm.read_factory_settings(use_empty=True)
        assert 'FINISHED' in B.ops.import_scene.gltf(filepath=str(folder/(name+'_'+mode+'.glb')))
        objects=list(B.context.scene.objects)
        meshes=[o for o in objects if o.type=='MESH']
        assert all(len(o.data.polygons)>0 for o in meshes)
        pts=[o.matrix_world@Vector(p) for o in meshes for p in o.bound_box]
        spans=[round(max(p[i] for p in pts)-min(p[i] for p in pts),3) for i in range(3)]
        tris=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes)
        joints=[o for o in objects if 'axis' in o]
        result[mode]=dict(meshes=len(meshes),xyz=spans,triangles=tris,axes=len(joints))
        print(name,mode,result[mode],flush=True)
        if mode=='Collision':
            assert len(meshes)==shape
            continue
        assert abs(spans[1]-length)<.12 and len(meshes)==n and tris<last and len(joints)==axes
        last=tris
        for o in joints:
            mesh=next(m for m in o.children if m.type=='MESH')
            axis=2 if 'Door' in o.name or 'FrontFork' in o.name else 0
            if name=='Raven900' and 'Front_Wheel' in o.name:assert o.parent and 'FrontFork' in o.parent.name
            assert o['axis']==('local Y' if axis else 'local X')
            before=mesh.matrix_world.copy()
            o.rotation_mode='XYZ'
            o.rotation_euler[axis]=math.radians(o.get('open_degrees',32))
            B.context.view_layer.update()
            assert before!=mesh.matrix_world
(base/'verification.json').write_text(json.dumps(report,indent=2))
print('PASS')
