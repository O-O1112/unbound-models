import bpy as B,math
from pathlib import Path
from mathutils import Vector
prev=10**8
assert len(list(Path('.').glob('Vesper48_*.glb')))==4
for f in sorted(Path('.').glob('Vesper48_*.glb')):
    B.ops.wm.read_factory_settings(use_empty=True)
    assert 'FINISHED' in B.ops.import_scene.gltf(filepath=str(f.resolve()))
    objects=list(B.context.scene.objects)
    meshes=[o for o in objects if o.type=='MESH']
    pts=[o.matrix_world@Vector(p) for o in meshes for p in o.bound_box]
    spans=[round(max(p[i] for p in pts)-min(p[i] for p in pts),3) for i in range(3)]
    tris=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes)
    print(f.name,len(meshes),spans,tris,flush=True)
    if 'Collision' in f.name:
        assert len(meshes)==6
        continue
    assert len(meshes)==12 and tris<prev and 4.8<spans[1]<5 and 2.2<spans[0]<2.4
    prev=tris
    joints=[o for o in objects if 'axis' in o]
    assert len(joints)==10 and sum('open_degrees' in o for o in joints)==6
    for o in joints:
        assert len(o.children)==1
        axis=2 if 'Door' in o.name else 0
        assert o['axis']==('local Y' if axis else 'local X')
        before=o.children[0].matrix_world.copy()
        o.rotation_mode='XYZ'
        o.rotation_euler[axis]=math.radians(o.get('open_degrees',90))
        B.context.view_layer.update()
        assert before!=o.children[0].matrix_world
print('PASS')
