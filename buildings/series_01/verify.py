import bpy as B
from pathlib import Path
import json,sys
root=Path(__file__).resolve().parent
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for row in json.loads((root/'catalog.json').read_text(encoding='utf8')):
    name=row[0]
    if args and name[:2] not in args:continue
    folder=root/name
    assert 'FINISHED' in B.ops.wm.open_mainfile(filepath=str(folder/(name+'.blend')))
    assert B.context.scene.camera
    for key in ['LOD0','LOD1','LOD2','Collision']:
        assert name+'_'+key in B.data.collections
    for key in ['LOD0','LOD1','LOD2','Collision']:
        B.ops.wm.read_factory_settings(use_empty=True)
        f=folder/(name+'_'+key+'.glb')
        assert 'FINISHED' in B.ops.import_scene.gltf(filepath=str(f))
        meshes=[o for o in B.context.scene.objects if o.type=='MESH']
        assert meshes and all(o.data.polygons for o in meshes),f
        if key=='LOD0':
            assert any(o.name.startswith('B1_') for o in meshes)
            assert any(o.name.startswith('F01_Glass') for o in meshes) or name=='15_Ramp'
        if key=='Collision':assert all('Collision' in o.name for o in meshes)
    print('PASS',name,flush=True)
