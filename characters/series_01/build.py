import bpy as B
import bmesh
import json
import math
import sys
import numpy as np
from math import sin, cos, pi
from mathutils import Vector, Matrix
from pathlib import Path

base = Path(__file__).resolve().parent
catalog = json.loads((base / 'catalog.json').read_text(encoding='utf8'))
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

skin_arg = next((a[5:] for a in args if a.startswith('skin=')), '')
outfit_arg = next((a[7:] for a in args if a.startswith('outfit=')), '')
hair_arg = next((a[5:] for a in args if a.startswith('hair=')), '')
seed_arg = int(next((a[5:] for a in args if a.startswith('seed=')), '0'))
draft_mode = 'draft' in args

C = B.context
C.preferences.filepaths.save_version = 0

PALETTE = {
    'skin_light': ('e4bba0', 'skin', 0.48, 0.0),
    'skin_med': ('c99878', 'skin', 0.48, 0.0),
    'skin_tan': ('b07c59', 'skin', 0.48, 0.0),
    'skin_deep': ('7a513a', 'skin', 0.48, 0.0),
    'skin_elder': ('d8b29b', 'skin', 0.56, 0.0),
    'hair_black': ('1c1c20', 'hair', 0.62, 0.0),
    'hair_brown': ('4e3422', 'hair', 0.64, 0.0),
    'hair_blonde': ('b8935c', 'hair', 0.60, 0.0),
    'hair_auburn': ('7a3524', 'hair', 0.62, 0.0),
    'hair_silver': ('b8bcc2', 'hair', 0.56, 0.0),
    'eye_white': ('eceae4', 'gloss', 0.14, 0.0),
    'eye_dark': ('191d24', 'gloss', 0.10, 0.0),
    'lip': ('b77b74', 'skin', 0.42, 0.0),
    'navy': ('233248', 'fabric', 0.84, 0.0),
    'police_blue': ('1d2c42', 'fabric', 0.80, 0.0),
    'shirt_blue': ('6e93b8', 'fabric', 0.82, 0.0),
    'scrub_teal': ('2f7a7c', 'fabric', 0.84, 0.0),
    'scrub_light': ('6fa8bd', 'fabric', 0.84, 0.0),
    'charcoal': ('2c3035', 'fabric', 0.86, 0.0),
    'tactical': ('252a2e', 'fabric', 0.78, 0.0),
    'olive': ('4a543c', 'fabric', 0.86, 0.0),
    'khaki': ('a6916d', 'fabric', 0.86, 0.0),
    'camel': ('a37c4d', 'fabric', 0.86, 0.0),
    'burgundy': ('6e2a33', 'fabric', 0.84, 0.0),
    'denim': ('324d6e', 'fabric', 0.88, 0.0),
    'jeans_dark': ('263242', 'fabric', 0.88, 0.0),
    'white': ('e6e4de', 'fabric', 0.80, 0.0),
    'cream': ('dbd2c2', 'fabric', 0.84, 0.0),
    'gray': ('666b72', 'fabric', 0.86, 0.0),
    'slate': ('484f57', 'fabric', 0.84, 0.0),
    'apron_green': ('284e39', 'fabric', 0.86, 0.0),
    'flannel_red': ('8a3029', 'fabric', 0.88, 0.0),
    'fire_tan': ('9e8253', 'fabric', 0.82, 0.0),
    'hivis_yellow': ('d9e22c', 'hivis', 0.42, 0.0),
    'hivis_orange': ('e86522', 'hivis', 0.42, 0.0),
    'reflective': ('dbe5e8', 'emissive', 0.24, 0.55),
    'hoodie_red': ('99322c', 'fabric', 0.88, 0.0),
    'hoodie_teal': ('2b6b73', 'fabric', 0.88, 0.0),
    'leather': ('232428', 'leather', 0.44, 0.0),
    'leather_brown': ('5a3822', 'leather', 0.48, 0.0),
    'boot': ('2a2520', 'leather', 0.56, 0.0),
    'sole': ('1b1c1e', 'matte', 0.86, 0.0),
    'metal': ('88929b', 'metal', 0.26, 0.90),
    'brass': ('d0a54a', 'metal', 0.24, 0.92),
    'helmet_yellow': ('dfb524', 'gloss', 0.24, 0.05),
    'helmet_red': ('b52a24', 'gloss', 0.24, 0.05),
    'visor': ('213244', 'glass', 0.12, 0.35),
    'bag_blue': ('335375', 'fabric', 0.86, 0.0),
    'cardboard': ('b58b5b', 'matte', 0.84, 0.0),
    'stage': ('5a5d62', 'stage', 0.90, 0.0),
}


def hex_lin(h):
    return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def tileable_noise(n, freq, rng):
    g = rng.random((freq, freq)).astype(np.float32)
    y = np.linspace(0, freq, n, endpoint=False)
    x = np.linspace(0, freq, n, endpoint=False)
    yi = np.floor(y).astype(int)
    xi = np.floor(x).astype(int)
    yf = (y - yi)[:, None]
    xf = (x - xi)[None, :]
    yf = yf * yf * (3.0 - 2.0 * yf)
    xf = xf * xf * (3.0 - 2.0 * xf)
    y1 = (yi + 1) % freq
    x1 = (xi + 1) % freq
    top = g[np.ix_(yi, xi)] * (1.0 - xf) + g[np.ix_(yi, x1)] * xf
    bot = g[np.ix_(y1, xi)] * (1.0 - xf) + g[np.ix_(y1, x1)] * xf
    return (top * (1.0 - yf) + bot * yf).astype(np.float32)


def fbm(n, octaves, rng):
    acc = np.zeros((n, n), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    for f in octaves:
        acc += amp * tileable_noise(n, f, rng)
        norm += amp
        amp *= 0.5
    return (acc / max(norm, 1e-6)) * 2.0 - 1.0


def height_to_normal(height, strength=2.0):
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    nx, ny, nz = -dx, dy, np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0).astype(np.float32)


def pack_image(name, rgb_arr, colorspace='sRGB'):
    n = rgb_arr.shape[0]
    im = B.data.images.new(name, n, n, alpha=False)
    im.colorspace_settings.name = colorspace
    arr = np.ones((n, n, 4), dtype=np.float32)
    arr[:, :, :3] = np.clip(rgb_arr, 0.0, 1.0)
    im.pixels.foreach_set(arr.ravel())
    im.update()
    im.pack()
    return im


def setup():
    global S, mats
    B.ops.wm.read_factory_settings(use_empty=True)
    S = C.scene
    S.render.engine = 'CYCLES'
    S.cycles.samples = 4 if draft_mode else 10
    S.cycles.max_bounces = 4
    S.cycles.use_denoising = True
    S.render.use_persistent_data = True
    S.render.resolution_percentage = 100
    S.view_settings.view_transform = 'AgX'
    S.view_settings.look = 'AgX - Medium High Contrast'
    prefs = C.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices_for_type('OPTIX')
        for dev in prefs.devices:
            dev.use = (dev.type == 'OPTIX')
        if any(d.use for d in prefs.devices):
            S.cycles.device = 'GPU'
    except Exception:
        pass
    mats = {}


def material(key):
    if key in mats:
        return mats[key]
    h, kind, rough, metal = PALETTE[key]
    if skin_arg and key.startswith('skin_'):
        h = skin_arg
    if hair_arg and key.startswith('hair_'):
        h = hair_arg
    if outfit_arg and key in ('navy', 'charcoal', 'olive', 'burgundy', 'camel', 'hoodie_red', 'hoodie_teal', 'denim', 'police_blue', 'fire_tan', 'apron_green', 'flannel_red', 'tactical'):
        h = outfit_arg
    col_lin = np.array(hex_lin(h), dtype=np.float32)
    m = B.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get('Principled BSDF').inputs
    bs['Base Color'].default_value = (*col_lin, 1.0)
    m.diffuse_color = (*col_lin, 1.0)
    bs['Metallic'].default_value = metal
    bs['Roughness'].default_value = rough
    if kind == 'skin' and 'Subsurface Weight' in bs:
        bs['Subsurface Weight'].default_value = 0.16
    if kind == 'glass':
        bs['Alpha'].default_value = 0.48
    if kind == 'emissive':
        bs['Emission Color'].default_value = (*col_lin, 1.0)
        bs['Emission Strength'].default_value = 0.35

    if kind in ('fabric', 'leather', 'skin', 'hair', 'hivis'):
        n = 128
        rng = np.random.default_rng(1201 + idx * 17 + sum(ord(c) for c in key) + seed_arg * 29)
        y, x = np.mgrid[:n, :n] / float(n)
        n_base = fbm(n, [4, 8, 16, 32], rng)
        img = np.broadcast_to(col_lin, (n, n, 3)).copy()
        height = n_base.copy()
        bump_str = 0.0
        if kind == 'fabric':
            weave = (np.sin(x * 110 * pi) + np.sin(y * 110 * pi)) * 0.14
            height = weave + n_base * 0.25
            bump_str = 1.4
            img *= np.clip(0.94 + 0.12 * n_base + 0.05 * weave, 0.70, 1.14)[:, :, None]
        elif kind == 'leather':
            height = n_base * 0.6
            bump_str = 1.6
            img *= np.clip(0.92 + 0.14 * n_base, 0.68, 1.14)[:, :, None]
        elif kind == 'skin':
            height = n_base * 0.12
            bump_str = 0.4
            img *= np.clip(0.97 + 0.05 * n_base, 0.88, 1.06)[:, :, None]
        elif kind == 'hair':
            strand = np.sin(x * 96 * pi + n_base * 1.4) * 0.20
            height = strand + n_base * 0.2
            bump_str = 1.8
            img *= np.clip(0.90 + 0.20 * strand, 0.60, 1.18)[:, :, None]
        elif kind == 'hivis':
            bump_str = 0.6
            img *= np.clip(0.96 + 0.08 * n_base, 0.85, 1.08)[:, :, None]

        col_im = pack_image(key + '_finish', np.clip(img, 0.0, 1.0) ** (1.0 / 2.2), 'sRGB')
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = col_im
        tex.location = (-460, 210)
        nt.links.new(tex.outputs['Color'], bs['Base Color'])

        if bump_str > 0:
            nmap_im = pack_image(key + '_normal', height_to_normal(height, bump_str), 'Non-Color')
            ntex = nt.nodes.new('ShaderNodeTexImage')
            ntex.image = nmap_im
            ntex.location = (-460, -100)
            nmap = nt.nodes.new('ShaderNodeNormalMap')
            nmap.location = (-180, -100)
            nmap.inputs['Strength'].default_value = 0.55
            nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
            nt.links.new(nmap.outputs['Normal'], bs['Normal'])

    mats[key] = m
    return m


def collection(name):
    c = B.data.collections.new(name)
    S.collection.children.link(c)
    return c


def link(name, data):
    obj = B.data.objects.new(name, data)
    col.objects.link(obj)
    if root:
        obj.parent = root
    return obj


def pivot(name, pos=(0, 0, 0)):
    obj = link(name, None)
    obj.location = pos
    obj.empty_display_size = 0.06
    return obj


def group(tag, pos=(0, 0, 0)):
    global root
    root = None
    root = pivot(tag, pos)
    root['module'] = tag
    return root


def proxy(x, y, z, w, d, h):
    hull.append((x, y, z, max(w, 0.05), max(d, 0.05), max(h, 0.05)))


def loft_rings(mat_key, rings_spec, segs=None, cap_bottom=True, cap_top=True):
    """rings_spec: list of (cx, cy, cz, rx, ry) elliptical horizontal cross-sections."""
    segs = segs or [22, 12, 6][level]
    verts, faces, rings = [], [], []
    for cx, cy, cz, rx, ry in rings_spec:
        ring = []
        for s in range(segs):
            a = 2 * pi * s / segs
            ring.append(len(verts))
            verts.append((cx + cos(a) * rx, cy + sin(a) * ry, cz))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            faces.append((r0[s], r0[ns], r1[ns], r1[s]))
    if cap_bottom:
        faces.append(tuple(reversed(rings[0])))
    if cap_top:
        faces.append(tuple(rings[-1]))
    data = B.data.meshes.new(mat_key)
    data.from_pydata(verts, [], faces)
    data.update()
    for p in data.polygons:
        p.use_smooth = (segs >= 10)
    o = link(mat_key, data)
    o.data.materials.append(material(mat_key))
    return o


def limb_tube(mat_key, pts, radii, segs=None, ry_scale=1.0):
    segs = segs or [16, 9, 5][level]
    verts, faces, rings = [], [], []
    prev_up = Vector((1, 0, 0))
    n = len(pts)
    for i, (p, r) in enumerate(zip(pts, radii)):
        pv = Vector(p)
        if i == 0:
            t = (Vector(pts[1]) - pv).normalized()
        elif i == n - 1:
            t = (pv - Vector(pts[-2])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        up = prev_up - t * prev_up.dot(t)
        if up.length < 1e-4:
            alt = Vector((0, 1, 0)) if abs(t.y) < 0.8 else Vector((1, 0, 0))
            up = alt - t * alt.dot(t)
        up.normalize()
        prev_up = up
        side = t.cross(up).normalized()
        ring = []
        for s in range(segs):
            a = 2 * pi * s / segs
            off = up * (cos(a) * r) + side * (sin(a) * r * ry_scale)
            ring.append(len(verts))
            verts.append(tuple(pv + off))
        rings.append(ring)
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            faces.append((r0[s], r0[ns], r1[ns], r1[s]))
    faces.append(tuple(reversed(rings[0])))
    faces.append(tuple(rings[-1]))
    data = B.data.meshes.new(mat_key)
    data.from_pydata(verts, [], faces)
    data.update()
    for p in data.polygons:
        p.use_smooth = (segs >= 8)
    o = link(mat_key, data)
    o.data.materials.append(material(mat_key))
    return o


def ellipsoid(mat_key, x, y, z, rx, ry, rz, subdiv=None, rot=(0, 0, 0)):
    subdiv = subdiv if subdiv is not None else [2, 1, 0][level]
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz))
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:
        p.use_smooth = True
    o = link(mat_key, data)
    o.location = (x, y, z)
    o.rotation_euler = rot
    o.data.materials.append(material(mat_key))
    return o


def box(mat_key, x, y, z, w, d, h, bev=0.008, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * h))
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    o = link(mat_key, data)
    o.location = (x, y, z)
    o.rotation_euler = rot
    o.data.materials.append(material(mat_key))
    if bev > 0 and level < 2:
        b = o.modifiers.new('Bev', 'BEVEL')
        b.width = min(bev, w * 0.35, d * 0.35, h * 0.35)
        b.segments = 2 if level == 0 else 1
    for p in data.polygons:
        p.use_smooth = (bev > 0.015 and level == 0)
    return o


def cyl(mat_key, x, y, z, r, h, axis='Z', segs=None, r2=None):
    segs = segs or [20, 12, 6][level]
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else r2, depth=h)
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    o = link(mat_key, data)
    o.location = (x, y, z)
    o.rotation_euler = {'X': (0, pi / 2, 0), 'Y': (pi / 2, 0, 0), 'Z': (0, 0, 0)}[axis]
    for p in data.polygons:
        p.use_smooth = (len(p.vertices) == 4 and segs >= 10)
    o.data.materials.append(material(mat_key))
    return o


def build_human(
    scale=1.0,
    female=False,
    skin='skin_med',
    hair='hair_brown',
    hair_style='short',
    top='navy',
    shirt='white',
    pants='jeans_dark',
    shoe='boot',
    hat=None,
    vest=None,
    belt=True,
    badge=False,
    glasses=False,
    tie=None,
    apron=None,
    backpack=None,
    gloves=None,
    reflective=False,
    coat_long=False,
    steth=False,
    tank=False,
    parcel=False,
    briefcase=False,
    visor=False,
    bandana=None,
    tool_belt=False,
    radio=False,
    bulky=False,
):
    s = scale
    shoulder_w = (0.195 if female else 0.225) * (1.12 if bulky else 1.0) * s
    chest_rx = (0.155 if female else 0.180) * (1.12 if bulky else 1.0) * s
    chest_ry = (0.115 if female else 0.125) * (1.14 if bulky else 1.0) * s
    waist_rx = (0.125 if female else 0.152) * (1.10 if bulky else 1.0) * s
    hip_rx = (0.168 if female else 0.162) * (1.08 if bulky else 1.0) * s

    # --- LEGS ---
    group('Legs', (0, 0, 0.88 * s))
    hip_x = 0.095 * s
    for side in (-1, 1):
        lx = side * hip_x
        pts = [
            (lx, 0.0, 0.91 * s),
            (lx * 0.98, -0.006 * s, 0.68 * s),
            (lx * 0.95, 0.0, 0.48 * s),
            (lx * 0.92, 0.008 * s, 0.28 * s),
            (lx * 0.92, 0.0, 0.08 * s),
        ]
        rad = [0.090 * s, 0.078 * s, 0.062 * s, 0.062 * s, 0.048 * s]
        if bulky:
            rad = [r * 1.14 for r in rad]
        limb_tube(pants, pts, rad, ry_scale=1.06)
        if reflective:
            rr = 0.065 * s * (1.14 if bulky else 1.0)
            loft_rings('reflective', [(lx * 0.92, 0.006 * s, 0.22 * s, rr, rr * 1.06), (lx * 0.92, 0.006 * s, 0.26 * s, rr, rr * 1.06)], segs=[16, 10, 6][level], cap_bottom=False, cap_top=False)
        if hat == 'tac':
            box('leather', lx * 0.95, -0.056 * s, 0.48 * s, 0.085 * s, 0.032 * s, 0.10 * s, 0.015)
        # Shoe / boot with sole
        box(shoe, lx * 0.92, -0.045 * s, 0.052 * s, 0.098 * s, 0.232 * s, 0.078 * s, 0.024)
        box('sole', lx * 0.92, -0.045 * s, 0.014 * s, 0.104 * s, 0.240 * s, 0.025 * s, 0.008)

    # --- TORSO ---
    group('Torso', (0, 0, 1.18 * s))
    torso_rings = [
        (0, 0, 0.87 * s, hip_rx, 0.114 * s),
        (0, 0, 0.98 * s, waist_rx * 1.03, 0.108 * s),
        (0, 0, 1.14 * s, waist_rx, 0.104 * s),
        (0, -0.004 * s, 1.32 * s, chest_rx, chest_ry),
        (0, 0, 1.42 * s, shoulder_w * 0.88, 0.106 * s),
        (0, 0, 1.47 * s, 0.092 * s, 0.078 * s),
    ]
    loft_rings(top, torso_rings, segs=[24, 12, 6][level])
    if coat_long:
        skirt = [
            (0, 0, 0.62 * s, hip_rx * 1.20, 0.140 * s),
            (0, 0, 0.78 * s, hip_rx * 1.10, 0.130 * s),
            (0, 0, 0.90 * s, hip_rx * 1.03, 0.120 * s),
        ]
        loft_rings(top, skirt, segs=[20, 10, 6][level])
    # Clean collar ring tucked cleanly at neck base
    loft_rings(shirt, [(0, 0, 1.445 * s, 0.068 * s, 0.066 * s), (0, 0, 1.485 * s, 0.062 * s, 0.060 * s)], segs=[18, 10, 6][level], cap_bottom=False, cap_top=True)
    cyl(skin, 0, 0, 1.50 * s, 0.054 * s, 0.105 * s, r2=0.050 * s)
    if tie:
        box(tie, 0, -0.118 * s, 1.28 * s, 0.032 * s, 0.014 * s, 0.25 * s, 0.005)
    if belt:
        loft_rings('leather', [(0, 0, 0.90 * s, hip_rx * 1.02, 0.118 * s), (0, 0, 0.945 * s, hip_rx * 1.02, 0.118 * s)], segs=[20, 10, 6][level], cap_bottom=False, cap_top=False)
        box('brass', 0, -0.121 * s, 0.922 * s, 0.048 * s, 0.016 * s, 0.040 * s, 0.004)
    if tool_belt:
        for sx in (-0.15, 0.15):
            box('leather_brown', sx * s, -0.08 * s, 0.91 * s, 0.09 * s, 0.065 * s, 0.11 * s, 0.012)
    if vest:
        v_rings = [
            (0, 0, 0.98 * s, waist_rx * 1.09 + 0.012 * s, 0.124 * s),
            (0, 0, 1.14 * s, waist_rx * 1.09 + 0.012 * s, 0.120 * s),
            (0, -0.004 * s, 1.32 * s, chest_rx * 1.06 + 0.012 * s, chest_ry * 1.06 + 0.012 * s),
            (0, 0, 1.425 * s, shoulder_w * 0.72, 0.116 * s),
        ]
        loft_rings(vest, v_rings, segs=[24, 12, 6][level])
    if reflective:
        pad = 0.018 * s if vest else 0.006 * s
        loft_rings('reflective', [
            (0, 0, 1.04 * s, waist_rx * 1.06 + pad, 0.112 * s + pad),
            (0, 0, 1.08 * s, waist_rx * 1.06 + pad, 0.112 * s + pad),
        ], segs=[24, 12, 6][level], cap_bottom=False, cap_top=False)
        loft_rings('reflective', [
            (0, -0.004 * s, 1.26 * s, chest_rx * 1.04 + pad, chest_ry * 1.04 + pad),
            (0, -0.004 * s, 1.30 * s, chest_rx * 1.04 + pad, chest_ry * 1.04 + pad),
        ], segs=[24, 12, 6][level], cap_bottom=False, cap_top=False)
    if badge:
        box('brass', 0.078 * s, -0.126 * s, 1.32 * s, 0.036 * s, 0.012 * s, 0.042 * s, 0.005)
    if radio:
        box('leather', -0.105 * s, -0.132 * s, 1.33 * s, 0.042 * s, 0.026 * s, 0.095 * s, 0.005)
        cyl('metal', -0.118 * s, -0.132 * s, 1.42 * s, 0.005 * s, 0.11 * s)
    if apron:
        box(apron, 0, -0.118 * s, 0.94 * s, 0.30 * s, 0.022 * s, 0.68 * s, 0.012)
        box(apron, 0, -0.122 * s, 1.31 * s, 0.22 * s, 0.020 * s, 0.20 * s, 0.008)
    if steth:
        limb_tube('leather', [(-0.065 * s, -0.05 * s, 1.44 * s), (-0.08 * s, -0.13 * s, 1.32 * s), (0.0, -0.145 * s, 1.22 * s), (0.08 * s, -0.13 * s, 1.32 * s), (0.065 * s, -0.05 * s, 1.44 * s)], [0.009 * s] * 5, segs=6)
        cyl('metal', 0.0, -0.148 * s, 1.19 * s, 0.022 * s, 0.014 * s, 'Y')

    # --- ARMS (clean A-pose with rounded deltoid shoulder caps!) ---
    group('Arms', (0, 0, 1.36 * s))
    hand_mat = gloves or skin
    for side in (-1, 1):
        sx = side * shoulder_w
        sr = 0.062 * s * (1.12 if bulky else 1.0)
        ellipsoid(top, sx * 0.88, 0.0, 1.362 * s, sr * 1.06, sr * 1.04, sr * 1.04, subdiv=2)
        pts = [
            (sx * 0.90, 0.0, 1.36 * s),
            (sx * 1.14, 0.0, 1.20 * s),
            (sx * 1.32, -0.016 * s, 1.03 * s),
            (sx * 1.46, -0.030 * s, 0.87 * s),
        ]
        rad = [0.064 * s, 0.054 * s, 0.046 * s, 0.036 * s]
        if bulky:
            rad = [r * 1.15 for r in rad]
        limb_tube(top, pts, rad)
        ellipsoid(hand_mat, sx * 1.49, -0.036 * s, 0.81 * s, 0.038 * s, 0.028 * s, 0.062 * s, subdiv=1)
        ellipsoid(hand_mat, sx * 1.46, -0.062 * s, 0.83 * s, 0.015 * s, 0.015 * s, 0.032 * s, subdiv=0, rot=(0.45, 0, 0))
    if briefcase:
        box('leather_brown', shoulder_w * 1.54, -0.04 * s, 0.61 * s, 0.11 * s, 0.42 * s, 0.30 * s, 0.014)
        box('brass', shoulder_w * 1.54, -0.04 * s, 0.78 * s, 0.035 * s, 0.12 * s, 0.045 * s, 0.005)
    if parcel:
        box('cardboard', -shoulder_w * 1.48, -0.09 * s, 0.98 * s, 0.28 * s, 0.34 * s, 0.22 * s, 0.008)

    # --- HEAD ---
    group('Head', (0, 0, 1.62 * s))
    ellipsoid(skin, 0, 0, 1.625 * s, 0.092 * s, 0.106 * s, 0.126 * s, subdiv=[3, 2, 1][level])
    # Subtle nose & ears
    ellipsoid(skin, 0, -0.102 * s, 1.615 * s, 0.015 * s, 0.022 * s, 0.026 * s, subdiv=1)
    for side in (-1, 1):
        ellipsoid(skin, side * 0.090 * s, 0.004 * s, 1.618 * s, 0.014 * s, 0.020 * s, 0.028 * s, subdiv=0)
        # Clean recessed natural eyes + eyebrows
        ellipsoid('eye_white', side * 0.034 * s, -0.091 * s, 1.638 * s, 0.014 * s, 0.007 * s, 0.009 * s, subdiv=1)
        ellipsoid('eye_dark', side * 0.034 * s, -0.097 * s, 1.638 * s, 0.007 * s, 0.005 * s, 0.007 * s, subdiv=0)
        box(hair, side * 0.035 * s, -0.094 * s, 1.662 * s, 0.034 * s, 0.010 * s, 0.008 * s, 0.003)
    # Subtle lip line
    ellipsoid('lip', 0, -0.092 * s, 1.568 * s, 0.024 * s, 0.008 * s, 0.007 * s, subdiv=0)
    if glasses:
        for side in (-1, 1):
            box('metal', side * 0.038 * s, -0.114 * s, 1.635 * s, 0.048 * s, 0.012 * s, 0.028 * s, 0.004)
        box('metal', 0, -0.115 * s, 1.638 * s, 0.028 * s, 0.010 * s, 0.008 * s, 0.002)
    if bandana:
        loft_rings(bandana, [(0, -0.02 * s, 1.52 * s, 0.092 * s, 0.105 * s), (0, -0.02 * s, 1.60 * s, 0.096 * s, 0.112 * s)], segs=[18, 10, 6][level])

    # Hair (smooth subdiv=2 cleanly clearing subdiv=3 head!)
    if hair_style == 'short':
        ellipsoid(hair, 0, 0.014 * s, 1.682 * s, 0.099 * s, 0.114 * s, 0.096 * s, subdiv=2)
    elif hair_style == 'bob':
        ellipsoid(hair, 0, 0.022 * s, 1.665 * s, 0.106 * s, 0.122 * s, 0.106 * s, subdiv=2)
        box(hair, 0, 0.048 * s, 1.56 * s, 0.21 * s, 0.14 * s, 0.14 * s, 0.045)
    elif hair_style == 'ponytail':
        ellipsoid(hair, 0, 0.016 * s, 1.682 * s, 0.100 * s, 0.115 * s, 0.096 * s, subdiv=2)
        limb_tube(hair, [(0, 0.11 * s, 1.66 * s), (0, 0.16 * s, 1.56 * s), (0, 0.15 * s, 1.44 * s)], [0.036 * s, 0.032 * s, 0.018 * s], segs=8)
    elif hair_style == 'bun':
        ellipsoid(hair, 0, 0.016 * s, 1.682 * s, 0.100 * s, 0.115 * s, 0.096 * s, subdiv=2)
        ellipsoid(hair, 0, 0.125 * s, 1.68 * s, 0.048 * s, 0.048 * s, 0.048 * s, subdiv=1)

    # Hats / Helmets
    if hat == 'police':
        cyl('police_blue', 0, 0, 1.72 * s, 0.114 * s, 0.078 * s, r2=0.126 * s)
        box('leather', 0, -0.095 * s, 1.685 * s, 0.18 * s, 0.095 * s, 0.014 * s, 0.006, rot=(0.14, 0, 0))
        box('brass', 0, -0.122 * s, 1.725 * s, 0.032 * s, 0.012 * s, 0.036 * s, 0.004)
    elif hat == 'tac':
        ellipsoid('tactical', 0, 0.008 * s, 1.685 * s, 0.118 * s, 0.134 * s, 0.102 * s, subdiv=2)
        if visor:
            box('visor', 0, -0.114 * s, 1.64 * s, 0.165 * s, 0.032 * s, 0.056 * s, 0.01)
    elif hat == 'hardhat':
        ellipsoid('helmet_yellow', 0, 0.005 * s, 1.695 * s, 0.116 * s, 0.134 * s, 0.095 * s, subdiv=2)
        cyl('helmet_yellow', 0, 0, 1.685 * s, 0.136 * s, 0.018 * s)
    elif hat == 'fire':
        ellipsoid('helmet_red', 0, 0.005 * s, 1.70 * s, 0.120 * s, 0.138 * s, 0.100 * s, subdiv=2)
        cyl('helmet_red', 0, 0.015 * s, 1.682 * s, 0.145 * s, 0.020 * s)
        box('visor', 0, -0.116 * s, 1.64 * s, 0.16 * s, 0.024 * s, 0.058 * s, 0.008)
    elif hat == 'cap':
        ellipsoid(top, 0, 0.01 * s, 1.69 * s, 0.108 * s, 0.120 * s, 0.084 * s, subdiv=1)
        box(top, 0, -0.105 * s, 1.675 * s, 0.165 * s, 0.12 * s, 0.014 * s, 0.006, rot=(0.12, 0, 0))
    elif hat == 'beanie':
        ellipsoid('charcoal', 0, 0.01 * s, 1.69 * s, 0.108 * s, 0.122 * s, 0.095 * s, subdiv=1)
        cyl('slate', 0, 0.005 * s, 1.665 * s, 0.112 * s, 0.042 * s)
    elif hat == 'chef':
        cyl('white', 0, 0, 1.74 * s, 0.106 * s, 0.12 * s)
        ellipsoid('white', 0, 0, 1.84 * s, 0.132 * s, 0.132 * s, 0.092 * s, subdiv=2)

    # --- OPTIONAL BACKPACK / SCBA TANK ---
    if backpack:
        group('Gear', (0, 0.18 * s, 1.18 * s))
        box(backpack, 0, 0.195 * s, 1.19 * s, 0.30 * s, 0.14 * s, 0.42 * s, 0.036)
        box(backpack, 0, 0.255 * s, 1.10 * s, 0.24 * s, 0.06 * s, 0.20 * s, 0.02)
    elif tank:
        group('Gear', (0, 0.20 * s, 1.18 * s))
        cyl('hivis_yellow', 0, 0.21 * s, 1.22 * s, 0.085 * s, 0.52 * s)
        cyl('metal', 0, 0.21 * s, 1.50 * s, 0.042 * s, 0.08 * s)

    proxy(0, 0, 0.89 * s, 0.56 * s, 0.36 * s, 1.78 * s)


def build_fps_arms():
    """Dedicated First-Person Viewmodel Arms + Tactical Gloves."""
    lens = [0.068, 0.082, 0.076, 0.060]
    for grp_name, side in (('LeftArm', -1), ('RightArm', 1)):
        group(grp_name, (side * 0.24, 0, 0.0))
        limb_tube('tactical', [(side * 0.34, 0.28, -0.06), (side * 0.26, 0.08, -0.02), (side * 0.19, -0.14, 0.0)], [0.060, 0.054, 0.046])
        cyl('leather', side * 0.19, -0.15, 0.0, 0.047, 0.040, 'Y')
        box('leather', side * 0.18, -0.215, 0.0, 0.084, 0.100, 0.038, 0.016)
        for i, fl in enumerate(lens):
            fx = side * (0.21 - i * 0.021)
            limb_tube('leather', [(fx, -0.265, 0.0), (fx, -0.265 - fl, -0.008)], [0.010, 0.008], segs=8)
            ellipsoid('leather', fx, -0.265 - fl, -0.008, 0.009, 0.010, 0.009, subdiv=0)
        limb_tube('leather', [(side * 0.138, -0.21, 0.008), (side * 0.116, -0.272, 0.020)], [0.012, 0.009], segs=8)
        ellipsoid('leather', side * 0.116, -0.272, 0.020, 0.010, 0.011, 0.010, subdiv=0)

    proxy(0, -0.04, 0.0, 0.78, 0.68, 0.18)


BUILDERS = {
    1: lambda: build_human(skin='skin_med', hair='hair_black', top='navy', shirt='white', pants='jeans_dark'),
    2: lambda: build_human(scale=0.95, female=True, skin='skin_light', hair='hair_brown', hair_style='bob', top='camel', shirt='cream', pants='charcoal'),
    3: lambda: build_human(scale=1.01, skin='skin_light', hair='hair_black', top='charcoal', shirt='white', pants='charcoal', tie='burgundy', briefcase=True),
    4: lambda: build_human(scale=0.96, female=True, skin='skin_med', hair='hair_black', hair_style='ponytail', top='navy', shirt='white', pants='navy', briefcase=True),
    5: lambda: build_human(scale=0.94, skin='skin_elder', hair='hair_silver', top='burgundy', shirt='cream', pants='khaki', glasses=True),
    6: lambda: build_human(scale=0.93, skin='skin_tan', hair='hair_auburn', top='hoodie_teal', shirt='white', pants='denim', backpack='bag_blue'),
    7: lambda: build_human(scale=1.01, skin='skin_med', hair='hair_black', top='police_blue', shirt='shirt_blue', pants='police_blue', hat='police', badge=True, radio=True),
    8: lambda: build_human(scale=1.03, bulky=True, skin='skin_med', hair='hair_black', top='tactical', shirt='tactical', pants='tactical', vest='charcoal', hat='tac', visor=True, gloves='leather', backpack='tactical'),
    9: lambda: build_human(scale=1.00, skin='skin_light', hair='hair_brown', top='camel', shirt='white', pants='slate', tie='charcoal', coat_long=True, badge=True),
    10: lambda: build_human(scale=1.00, skin='skin_tan', hair='hair_black', top='shirt_blue', shirt='white', pants='navy', hat='cap', badge=True, radio=True),
    11: lambda: build_human(scale=1.03, bulky=True, skin='skin_med', hair='hair_brown', top='fire_tan', shirt='charcoal', pants='fire_tan', hat='fire', reflective=True, gloves='leather_brown', tank=True),
    12: lambda: build_human(scale=0.99, skin='skin_light', hair='hair_blonde', top='police_blue', shirt='white', pants='police_blue', vest='hivis_yellow', reflective=True, steth=True, backpack='hoodie_red'),
    13: lambda: build_human(scale=1.00, skin='skin_light', hair='hair_black', top='white', shirt='scrub_teal', pants='scrub_teal', coat_long=True, steth=True, glasses=True),
    14: lambda: build_human(scale=0.95, female=True, skin='skin_med', hair='hair_brown', hair_style='bun', top='scrub_light', shirt='white', pants='scrub_light', badge=True),
    15: lambda: build_human(scale=0.97, skin='skin_tan', hair='hair_black', top='white', shirt='white', pants='charcoal', apron='hoodie_teal', badge=True),
    16: lambda: build_human(scale=1.01, skin='skin_light', hair='hair_brown', top='white', shirt='white', pants='charcoal', hat='chef', apron='white'),
    17: lambda: build_human(scale=0.96, female=True, skin='skin_light', hair='hair_auburn', hair_style='ponytail', top='cream', shirt='cream', pants='jeans_dark', apron='apron_green', hat='cap'),
    18: lambda: build_human(scale=1.00, skin='skin_deep', hair='hair_black', top='hivis_orange', shirt='navy', pants='navy', hat='cap', parcel=True),
    19: lambda: build_human(scale=1.02, bulky=True, skin='skin_tan', hair='hair_black', top='denim', shirt='gray', pants='denim', vest='hivis_yellow', reflective=True, hat='hardhat', tool_belt=True, gloves='leather_brown'),
    20: lambda: build_human(scale=1.00, skin='skin_med', hair='hair_brown', top='navy', shirt='gray', pants='navy', hat='cap', tool_belt=True, gloves='leather'),
    21: lambda: build_human(scale=1.02, bulky=True, skin='skin_deep', hair='hair_black', top='flannel_red', shirt='charcoal', pants='jeans_dark', hat='beanie', gloves='leather_brown'),
    22: lambda: build_human(scale=1.00, skin='skin_med', hair='hair_brown', top='olive', shirt='charcoal', pants='khaki', vest='tactical', gloves='leather', backpack='olive'),
    23: build_fps_arms,
    24: lambda: build_human(scale=0.99, skin='skin_tan', hair='hair_black', top='hoodie_red', shirt='charcoal', pants='jeans_dark', hat='beanie', bandana='charcoal', gloves='leather'),
}


def build_level(k):
    global col, root, level, hull
    level = 2 if k == 3 else k
    col = collection(f"{name}_{'Collision' if k == 3 else 'LOD' + str(k)}")
    root = None
    hull = []
    BUILDERS[idx]()
    if k == 3:
        for obj in list(col.objects):
            B.data.objects.remove(obj, do_unlink=True)
        seen = hull if hull else [(0, 0, 0.89, 0.56, 0.36, 1.78)]
        for j, (x, y, z, w, d, h) in enumerate(seen):
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            for v in bm.verts:
                v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * h))
            data = B.data.meshes.new(f'COL_{j:02d}')
            bm.to_mesh(data)
            bm.free()
            o = B.data.objects.new(f'COL_{j:02d}', data)
            o.location = (x, y, z)
            col.objects.link(o)
        return col

    for obj in col.objects:
        if obj.parent:
            obj.location -= obj.parent.location
    C.view_layer.update()
    parts = [o for o in col.objects if o.type == 'EMPTY']
    B.ops.object.select_all(action='DESELECT')
    for obj in col.objects:
        if obj.type == 'MESH':
            obj.select_set(True)
            C.view_layer.objects.active = obj
    if parts:
        B.ops.object.convert(target='MESH')
    B.ops.object.select_all(action='DESELECT')
    for p in parts:
        children = [c for c in p.children if c.type == 'MESH']
        assert children, f'{name} part {p.name} empty'
        for ch in children:
            ch.select_set(True)
        C.view_layer.objects.active = children[0]
        if len(children) > 1:
            B.ops.object.join()
        obj = C.object
        obj.name = f"{p['module']}_LOD{k}"
        B.ops.object.transform_apply(location=False, rotation=True, scale=True)
        obj.select_set(False)
        mesh = obj.data
        while mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers[0])
        uv = mesh.uv_layers.new(name='Surface')
        for f in mesh.polygons:
            ax = max(range(3), key=lambda i: abs(f.normal[i]))
            for j in f.loop_indices:
                v = mesh.vertices[mesh.loops[j].vertex_index].co
                uv.data[j].uv = (v[1 if ax == 0 else 0] * 1.4, v[1 if ax == 2 else 2] * 1.4)
        mesh.update()
    C.view_layer.update()
    return col


def ground_min_z(main_col, other_cols):
    pts = [o.matrix_world @ Vector(p) for o in main_col.objects if o.type == 'MESH' for p in o.bound_box]
    min_z = min(p.z for p in pts)
    if abs(min_z) > 1e-4:
        for grp in [main_col] + other_cols:
            for o in grp.objects:
                if o.parent is None:
                    o.location.z -= min_z
        C.view_layer.update()


def export_glb(grp, tag):
    B.ops.object.select_all(action='DESELECT')
    for o in grp.objects:
        o.select_set(True)
    B.ops.export_scene.gltf(
        filepath=str(out / f'{name}_{tag}.glb'),
        export_format='GLB',
        use_selection=True,
        export_extras=True,
        export_yup=True,
        export_tangents=False,
    )
    B.ops.object.select_all(action='DESELECT')


def setup_studio(main_col):
    global cam, col, root, focus, size, bounds, bg, lamps
    col = collection('Studio')
    root = None
    S.world = B.data.worlds.new('Studio')
    S.world.use_nodes = True
    bg = S.world.node_tree.nodes.get('Background').inputs
    bg[0].default_value = (0.52, 0.56, 0.62, 1.0)
    bg[1].default_value = 0.72
    cam = link('Camera', B.data.cameras.new('Camera'))
    S.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.clip_start = 0.001
    cam.data.clip_end = 500.0
    bounds = [o.matrix_world @ Vector(p) for o in main_col.objects if o.type == 'MESH' for p in o.bound_box]
    lo = Vector([min(p[i] for p in bounds) for i in range(3)])
    hi = Vector([max(p[i] for p in bounds) for i in range(3)])
    focus = (lo + hi) * 0.5
    size = max(max(hi - lo), 0.4)
    box('stage', focus.x, focus.y, lo.z - 0.05 * size, 60 * size, 60 * size, 0.10 * size, bev=0)
    lamps = []
    specs = [
        ((-0.82, -1.05, 1.28), 1.4, 0.72, 46.0, (1.0, 0.93, 0.84)),
        ((0.68, 0.82, 0.92), 1.15, 0.48, 24.0, (0.78, 0.88, 1.0)),
        ((1.05, -0.55, 0.65), 0.95, 0.42, 14.0, (0.82, 0.92, 1.0)),
    ]
    for pos, w, h, energy, color in specs:
        light = B.data.lights.new('Area', 'AREA')
        light.shape = 'RECTANGLE'
        light.size = w * size
        light.size_y = h * size
        light.energy = energy * size * size
        light.color = color
        o = link('Area', light)
        o.location = focus + Vector(pos) * size
        o.rotation_euler = (focus - o.location).to_track_quat('-Z', 'Y').to_euler()
        lamps.append(light)


def frame_cam(night):
    direction = Vector((-0.38 if night else 0.34, -1.0, 0.56 if idx == 23 else 0.16))
    q = (-direction).to_track_quat('-Z', 'Y')
    pts = [q.inverted() @ (p - focus) for p in bounds]
    cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) * 0.5
    cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) * 0.5
    cam.location = focus + q @ Vector((cx, cy, size * 2.2))
    cam.rotation_euler = q.to_euler()
    w = max(p[0] for p in pts) - min(p[0] for p in pts)
    h = max(p[1] for p in pts) - min(p[1] for p in pts)
    if draft_mode:
        W, H = (512, 512)
    else:
        W, H = (840, 660) if w > h * 1.15 else (672, 840) if h > w * 1.25 else (760, 760)
    cam.data.ortho_scale = max(w / W, h / H) * max(W, H) * 1.14
    S.render.resolution_x = W
    S.render.resolution_y = H
    if night:
        bg[0].default_value = (0.08, 0.12, 0.22, 1.0)
        bg[1].default_value = 0.28
        lamps[0].energy *= 0.34
        lamps[0].color = (0.60, 0.76, 1.0)
        lamps[1].energy *= 0.44
        lamps[1].color = (0.42, 0.58, 0.90)
        lamps[2].energy *= 0.50
        lamps[2].color = (0.50, 0.68, 0.96)
        if 'reflective' in mats:
            mats['reflective'].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value = 2.4


def generate(i):
    global idx, name, out
    idx = i + 1
    name = catalog[i][0]
    suffix = ''
    if skin_arg or outfit_arg or hair_arg or seed_arg != 0:
        suffix = f'alt_{skin_arg or "s"}_{outfit_arg or "o"}_{hair_arg or "h"}_{seed_arg}'
    out = (base / suffix / name) if suffix else (base / name)
    out.mkdir(parents=True, exist_ok=True)
    print('BEGIN', name, flush=True)
    setup()
    main = build_level(0)
    others = [build_level(1), build_level(2), build_level(3)]
    ground_min_z(main, others)
    export_glb(main, 'LOD0')
    for k, grp in enumerate(others, start=1):
        export_glb(grp, f'LOD{k}' if k < 3 else 'Collision')
        grp.hide_viewport = True
        grp.hide_render = True
    setup_studio(main)
    frame_cam(False)
    B.ops.wm.save_as_mainfile(filepath=str(out / f'{name}.blend'))
    for tag in ('Day', 'Night'):
        if tag == 'Night':
            frame_cam(True)
        S.render.filepath = str(out / f'{tag}.png')
        B.ops.render.render(write_still=True)
    print('DONE', name, flush=True)


target_tokens = [a for a in args if not ('=' in a or a == 'draft')]
for i, entry in enumerate(catalog):
    if 'all' in target_tokens or entry[0][:2] in target_tokens:
        generate(i)
