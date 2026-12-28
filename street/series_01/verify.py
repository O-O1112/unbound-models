import bpy as B,json,struct,sys,math
from pathlib import Path
from mathutils import Vector
base=Path(__file__).resolve().parent
catalog=json.loads((base/'catalog.json').read_text(encoding='utf8'))
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
report={}
for name,caption,category in catalog:
    if args and name[:2] not in args:continue
    folder=base/name
    for tag in ['Day','Night']:
        data=(folder/(tag+'.png')).read_bytes()
        assert data[:8]==b'\x89PNG\r\n\x1a\n' and min(struct.unpack_from('>II',data,16))>=600
    assert 'FINISHED' in B.ops.wm.open_mainfile(filepath=str(folder/(name+'.blend')))
    assert B.context.scene.camera
    assert all(im.packed_file for im in B.data.images if im.name.endswith('_finish'))
    info=report[name]={'name':caption,'category':category,'triangles':[]}
    for tag in ('LOD0','LOD1','LOD2','Collision'):
        f=folder/(name+'_'+tag+'.glb')
        buf=f.read_bytes()
        magic,ver,total,n=struct.unpack_from('<4sIII',buf)
        assert magic==b'glTF' and ver==2 and total==len(buf)
        g=json.loads(buf[20:20+n])
        assert all('bufferView' in im for im in g.get('images',[]))
        B.ops.wm.read_factory_settings(use_empty=True)
        assert 'FINISHED' in B.ops.import_scene.gltf(filepath=str(f))
        objects=B.context.scene.objects
        meshes=[o for o in objects if o.type=='MESH']
        assert meshes and all(o.data.polygons for o in meshes)
        pts=[o.matrix_world@Vector(p) for o in meshes for p in o.bound_box]
        extents=[max(p[i] for p in pts)-min(p[i] for p in pts) for i in range(3)]
        assert all(math.isfinite(e) and e>0 for e in extents)
        if tag=='Collision':
            assert all(o.name.startswith('COL_') and len(o.data.polygons)==12 for o in meshes)
            info['boxes']=len(meshes)
            continue
        nodes={p['module']:p for p in objects if 'module' in p}
        assert len(nodes)==len(meshes)>=2 and all(len(p.children)==1 for p in nodes.values()),f
        if tag=='LOD0':
            info['parts']=list(nodes)
            info['bounds']=[round(e,3) for e in extents]
            refs={k:o.location.copy() for k,o in nodes.items()}
            if int(name[:2]) in [1,2,3,11,12,13,14,17,19,31,36,37,38,39,40]:
                assert any(any(m.get('emissiveFactor',[])) for m in g['materials']),f
        else:
            assert set(nodes)==set(refs)
            assert all((node.location-refs[key]).length<.0005 for key,node in nodes.items())
        tris=sum(len(o.data.polygons) for o in meshes)
        assert not info['triangles'] or tris<info['triangles'][-1],f
        info['triangles'].append(tris)
        for o in nodes.values():
            child=o.children[0];pos=child.matrix_world.translation.copy()
            o.location.x+=.1
            B.context.view_layer.update()
            assert (child.matrix_world.translation-pos).length>.095
    print('PASS',name,info,flush=True)
if len(report)==40:(base/'verified.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
