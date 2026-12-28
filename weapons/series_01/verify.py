import bpy as B, json, struct, math
from pathlib import Path
from mathutils import Vector
base=Path(__file__).resolve().parent
report={}
for name in ["VX-9","Sentinel45","Kestrel7","ARX-56","Vanguard12","Spectre80","Talon","Ranger","Ironwood","Breaker"]:
    folder=base/name
    assert 'FINISHED' in B.ops.wm.open_mainfile(filepath=str(folder/(name+'.blend')))
    assert B.context.scene.camera and all(im.packed_file for im in B.data.images if im.name.endswith(('_base','_normal')))
    result=report[name]={}
    last=float('inf')
    for mode in ['LOD0','LOD1','LOD2','Arctic']:
        f=folder/(name+'_'+mode+'.glb')
        binary=f.read_bytes()
        magic,version,total,count=struct.unpack_from('<4sIII',binary)
        assert magic==b'glTF' and version==2 and total==len(binary)
        g=json.loads(binary[20:20+count])
        assert all('bufferView' in t for t in g.get('images',[]))
        for mesh in g['meshes']:
            for p in mesh['primitives']:
                assert {'TANGENT','TEXCOORD_0','NORMAL','POSITION'}<=set(p['attributes']),f
        if mode!='Arctic':
            assert any('normalTexture' in m for m in g['materials'])
        B.ops.wm.read_factory_settings(use_empty=True)
        assert 'FINISHED' in B.ops.import_scene.gltf(filepath=str(f))
        objects=list(B.context.scene.objects)
        meshes=[o for o in objects if o.type=='MESH']
        nodes={o['part_id']:o for o in objects if 'part_id' in o}
        assert len(meshes)==len(nodes) and all(len(o.children)==1 for o in nodes.values())
        assert all(len(o.data.polygons)>0 for o in meshes)
        pts=[o.matrix_world@Vector(p) for o in meshes for p in o.bound_box]
        spans=[round(max(p[i] for p in pts)-min(p[i] for p in pts),4) for i in range(3)]
        tris=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes)
        result[mode]=dict(parts=list(nodes),triangles=tris,images=len(g.get('images',[])))
        if mode=='Arctic':
            assert list(nodes)==['Arctic']
            assert (nodes['Arctic'].location-ref).length<1e-5
        else:
            assert tris<last and 'Style' in nodes
            if mode=='LOD0':
                ref=nodes['Style'].location.copy()
                first=spans;ids=set(nodes)
            else:
                assert ids==set(nodes)
                assert abs(first[0]-spans[0])<.019
            last=tris
            for node in nodes.values():
                child=node.children[0]
                start=child.matrix_world.translation.copy()
                node.location.x+=.02
                B.context.view_layer.update()
                assert (child.matrix_world.translation-start).length>.019
    print('CHECKED',name,result,flush=True)
(base/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('PASS')
