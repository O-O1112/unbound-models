import bpy as B
import json
import math
import struct
import sys
from mathutils import Vector
from pathlib import Path

base = Path(__file__).resolve().parent
catalog = json.loads((base / 'catalog.json').read_text(encoding='utf8'))
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
report = {}

for name, caption, category in catalog:
    if args and name[:2] not in args:
        continue
    folder = base / name
    for tag in ('Day', 'Night'):
        data = (folder / f'{tag}.png').read_bytes()
        assert data[:8] == b'\x89PNG\r\n\x1a\n' and min(struct.unpack_from('>II', data, 16)) >= 600, f'{name} {tag}'
    assert 'FINISHED' in B.ops.wm.open_mainfile(filepath=str(folder / f'{name}.blend'))
    assert B.context.scene.camera
    assert all(im.packed_file for im in B.data.images if im.name.endswith('_finish')), f'{name} unpacked image'

    info = report[name] = {'name': caption, 'category': category, 'triangles': []}
    refs = None
    for tag in ('LOD0', 'LOD1', 'LOD2', 'Collision'):
        f = folder / f'{name}_{tag}.glb'
        buf = f.read_bytes()
        magic, ver, total, n = struct.unpack_from('<4sIII', buf)
        assert magic == b'glTF' and ver == 2 and total == len(buf), f'{name} {tag} header'
        g = json.loads(buf[20:20 + n])
        assert all('bufferView' in im for im in g.get('images', [])), f'{name} {tag} external image'

        B.ops.wm.read_factory_settings(use_empty=True)
        assert 'FINISHED' in B.ops.import_scene.gltf(filepath=str(f))
        objects = list(B.context.scene.objects)
        meshes = [o for o in objects if o.type == 'MESH']
        assert meshes and all(o.data.polygons for o in meshes), f'{name} {tag} empty mesh'
        pts = [o.matrix_world @ Vector(p) for o in meshes for p in o.bound_box]
        extents = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
        assert all(math.isfinite(e) and e > 0 for e in extents), f'{name} {tag} bad bounds'

        if tag == 'Collision':
            assert all(o.name.startswith('COL_') and len(o.data.polygons) == 12 for o in meshes), f'{name} collision'
            info['boxes'] = len(meshes)
            continue

        nodes = {p['module']: p for p in objects if 'module' in p}
        assert len(nodes) == len(meshes) >= 2 and all(len(p.children) == 1 for p in nodes.values()), f'{name} {tag} parts'
        if tag == 'LOD0':
            info['parts'] = list(nodes)
            info['bounds'] = [round(e, 3) for e in extents]
            refs = {k: o.location.copy() for k, o in nodes.items()}
            if int(name[:2]) in (4, 5, 7, 27, 32, 33, 34, 37):
                assert any(any(m.get('emissiveFactor', [])) for m in g.get('materials', [])), f'{name} missing emissive'
        else:
            assert set(nodes) == set(refs), f'{name} {tag} part mismatch'
            assert all((nodes[k].location - refs[k]).length < 0.001 for k in refs), f'{name} {tag} pivot drift'

        tris = sum(len(o.data.polygons) for o in meshes)
        assert not info['triangles'] or tris < info['triangles'][-1], f'{name} {tag} tris not decreasing: {info["triangles"]} -> {tris}'
        info['triangles'].append(tris)

        for o in nodes.values():
            ch = o.children[0]
            pos = ch.matrix_world.translation.copy()
            o.location.x += 0.1
            B.context.view_layer.update()
            assert (ch.matrix_world.translation - pos).length > 0.095, f'{name} {tag} parent link broken'

    print('PASS', name, info, flush=True)

if len(report) == len(catalog):
    (base / 'verified.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    print(f'ALL {len(report)} FURNITURE ASSETS VERIFIED', flush=True)
