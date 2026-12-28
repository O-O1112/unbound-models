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

wear = float(next((a[5:] for a in args if a.startswith('wear=')), '0.18'))
tint = next((a[5:] for a in args if a.startswith('tint=')), '')
seed_arg = int(next((a[5:] for a in args if a.startswith('seed=')), '0'))
draft_mode = 'draft' in args
assert 0.0 <= wear <= 1.0

C = B.context
C.preferences.filepaths.save_version = 0

PALETTE = {
    'oak': ('9e6f43', 'wood', 0.56, 0.0),
    'walnut': ('573a25', 'wood', 0.50, 0.0),
    'ash': ('c6a67d', 'wood', 0.58, 0.0),
    'fabric': ('5d6c75', 'fabric', 0.90, 0.0),
    'fabric_warm': ('b59f82', 'fabric', 0.90, 0.0),
    'fabric_green': ('4d6958', 'fabric', 0.90, 0.0),
    'fabric_cream': ('ddd6c7', 'fabric', 0.92, 0.0),
    'leather': ('6e422a', 'leather', 0.44, 0.0),
    'leather_dark': ('25272b', 'leather', 0.42, 0.0),
    'leather_red': ('7c2f2d', 'leather', 0.45, 0.0),
    'metal': ('2f343a', 'metal', 0.42, 0.80),
    'steel': ('adb6bc', 'brushed', 0.28, 0.88),
    'chrome': ('d7dce0', 'brushed', 0.16, 0.96),
    'brass': ('c39a50', 'brushed', 0.26, 0.92),
    'white': ('e6e4de', 'paint', 0.36, 0.0),
    'cream': ('dfd8ca', 'paint', 0.40, 0.0),
    'ceramic': ('ecece8', 'ceramic', 0.16, 0.0),
    'marble': ('dedbd4', 'marble', 0.20, 0.0),
    'glass': ('8eb8c2', 'glass', 0.10, 0.15),
    'dark_glass': ('1a2127', 'glass', 0.12, 0.25),
    'rubber': ('1e2024', 'matte', 0.82, 0.0),
    'screen': ('1b2633', 'screen', 0.22, 0.10),
    'screen_lit': ('385978', 'emissive', 0.20, 0.0),
    'lamp_warm': ('ffe0a3', 'emissive', 0.30, 0.0),
    'lamp_cool': ('d9f0ff', 'emissive', 0.25, 0.0),
    'shade': ('e9dec8', 'fabric', 0.88, 0.0),
    'cardboard': ('b58b5b', 'cardboard', 0.86, 0.0),
    'tape': ('d6bd8e', 'matte', 0.56, 0.0),
    'terracotta': ('b26243', 'ceramic', 0.78, 0.0),
    'soil': ('403022', 'matte', 0.95, 0.0),
    'leaf': ('3f6c31', 'matte', 0.56, 0.0),
    'leaf_hi': ('58883e', 'matte', 0.52, 0.0),
    'book_red': ('933630', 'matte', 0.74, 0.0),
    'book_blue': ('32557d', 'matte', 0.74, 0.0),
    'book_green': ('3d694b', 'matte', 0.74, 0.0),
    'book_gold': ('c29546', 'matte', 0.74, 0.0),
    'rug': ('7e6b58', 'rug', 0.96, 0.0),
    'rug_accent': ('b7aa94', 'rug', 0.96, 0.0),
    'cabinet_gray': ('666d74', 'paint', 0.42, 0.35),
    'teal': ('387378', 'paint', 0.42, 0.0),
    'orange': ('c96934', 'paint', 0.46, 0.0),
    'blue': ('37689e', 'paint', 0.44, 0.0),
    'stage': ('63615d', 'stage', 0.90, 0.0),
}

TINTABLE = {'fabric', 'fabric_warm', 'fabric_green', 'leather', 'leather_red', 'rug'}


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


def fbm(n, octaves, rng, stretch_x=1.0, stretch_y=1.0):
    acc = np.zeros((n, n), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    for f in octaves:
        if stretch_x == 1.0 and stretch_y == 1.0:
            acc += amp * tileable_noise(n, f, rng)
        else:
            fx = max(2, int(round(f * stretch_x)))
            fy = max(2, int(round(f * stretch_y)))
            g = rng.random((fy, fx)).astype(np.float32)
            y = np.linspace(0, fy, n, endpoint=False)
            x = np.linspace(0, fx, n, endpoint=False)
            yi = np.floor(y).astype(int)
            xi = np.floor(x).astype(int)
            yf = (y - yi)[:, None]
            xf = (x - xi)[None, :]
            yf = yf * yf * (3.0 - 2.0 * yf)
            xf = xf * xf * (3.0 - 2.0 * xf)
            y1 = (yi + 1) % fy
            x1 = (xi + 1) % fx
            acc += amp * ((g[np.ix_(yi, xi)] * (1 - xf) + g[np.ix_(yi, x1)] * xf) * (1 - yf)
                          + (g[np.ix_(y1, xi)] * (1 - xf) + g[np.ix_(y1, x1)] * xf) * yf)
        norm += amp
        amp *= 0.5
    return (acc / max(norm, 1e-6)) * 2.0 - 1.0


def height_to_normal(height, strength=2.4):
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
    if tint and key in TINTABLE:
        h = tint
    col_lin = np.array(hex_lin(h), dtype=np.float32)
    m = B.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get('Principled BSDF').inputs
    bs['Base Color'].default_value = (*col_lin, 1.0)
    m.diffuse_color = (*col_lin, 1.0)
    bs['Metallic'].default_value = metal
    bs['Roughness'].default_value = rough
    if kind == 'glass':
        bs['Alpha'].default_value = 0.16 if key == 'glass' else 0.72
        bs['Roughness'].default_value = 0.05
        if 'Transmission Weight' in bs:
            bs['Transmission Weight'].default_value = 0.65
    if kind == 'emissive':
        bs['Emission Color'].default_value = (*col_lin, 1.0)
        bs['Emission Strength'].default_value = 3.2 if key.startswith('lamp_') else 1.8

    if kind not in ('stage', 'glass', 'emissive'):
        n = 256
        rng = np.random.default_rng(901 + idx * 19 + sum(ord(c) for c in key) + seed_arg * 37)
        y, x = np.mgrid[:n, :n] / float(n)
        n_base = fbm(n, [4, 8, 16, 32], rng)
        n_fine = fbm(n, [16, 32, 64], rng)
        img = np.broadcast_to(col_lin, (n, n, 3)).copy()
        height = n_base.copy()
        bump_str = 0.0

        if kind == 'wood':
            grain = fbm(n, [6, 12, 24, 48], rng, stretch_x=0.35, stretch_y=2.8)
            rings = np.sin((y * 18.0 + n_base * 0.9) * pi) * 0.35 + grain * 0.65
            height = rings
            bump_str = 1.6
            img *= np.clip(0.90 + 0.24 * rings, 0.45, 1.24)[:, :, None]
        elif kind == 'fabric':
            warp = np.sin(x * 160.0 * pi) * 0.20 + np.sin(y * 160.0 * pi) * 0.20
            height = warp * 0.65 + n_base * 0.35
            bump_str = 1.8
            img *= np.clip(0.93 + 0.14 * n_base + 0.08 * warp, 0.62, 1.18)[:, :, None]
        elif kind == 'rug':
            band = ((np.sin(y * 14.0 * pi) > 0.68) | (np.sin(y * 28.0 * pi) > 0.88)).astype(np.float32)
            weave = (np.sin(x * 120.0 * pi) + np.sin(y * 120.0 * pi)) * 0.14
            height = weave + n_base * 0.25
            bump_str = 2.4
            acc = np.array(hex_lin(PALETTE['rug_accent'][0]), dtype=np.float32)
            img = img * (1.0 - band[:, :, None] * 0.55) + acc * (band[:, :, None] * 0.55)
            img *= np.clip(0.94 + 0.12 * n_base + 0.08 * weave, 0.60, 1.16)[:, :, None]
        elif kind == 'leather':
            pebble = fbm(n, [16, 32, 64], rng)
            height = pebble * 0.65 + n_base * 0.35
            bump_str = 1.8
            img *= np.clip(0.93 + 0.16 * n_base + 0.08 * pebble, 0.55, 1.18)[:, :, None]
        elif kind == 'brushed':
            streak = fbm(n, [8, 16, 32], rng, stretch_x=0.30, stretch_y=3.2)
            height = streak * 0.4
            bump_str = 1.0
            img *= np.clip(0.95 + 0.10 * streak, 0.72, 1.14)[:, :, None]
        elif kind == 'marble':
            vein = np.abs(np.sin((x * 2.2 + y * 1.6 + n_base * 1.8) * pi))
            vein_line = np.clip(1.0 - vein * 7.0, 0.0, 1.0)
            height = n_base * 0.12
            bump_str = 0.6
            img *= (1.0 - vein_line[:, :, None] * 0.30)
            img *= np.clip(0.96 + 0.07 * n_base, 0.80, 1.08)[:, :, None]
        elif kind == 'cardboard':
            flute = np.sin(y * 84.0 * pi) * 0.14
            height = flute + n_fine * 0.35
            bump_str = 1.8
            img *= np.clip(0.92 + 0.15 * n_base + 0.06 * flute, 0.62, 1.16)[:, :, None]
        elif kind in ('metal', 'paint'):
            height = n_base * 0.25 + n_fine * 0.2
            bump_str = 0.8
            img *= np.clip(0.95 + 0.10 * n_base, 0.72, 1.12)[:, :, None]
        else:
            height = n_base * 0.2
            bump_str = 0.7
            img *= np.clip(0.95 + 0.09 * n_base, 0.72, 1.12)[:, :, None]

        if wear > 0 and kind in ('wood', 'metal', 'paint', 'brushed', 'cardboard'):
            for _ in range(int(26 * wear)):
                sx, sy = int(rng.integers(0, n)), int(rng.integers(0, n))
                ln = int(rng.integers(8, 36))
                ang = rng.uniform(0, pi)
                xs = (sx + (np.arange(ln) * cos(ang)).astype(int)) % n
                ys = (sy + (np.arange(ln) * sin(ang)).astype(int)) % n
                img[ys, xs] *= 0.84
                height[ys, xs] -= 0.18

        col_im = pack_image(key + '_finish', np.clip(img, 0.0, 1.0) ** (1.0 / 2.2), 'sRGB')
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = col_im
        tex.location = (-480, 220)
        nt.links.new(tex.outputs['Color'], bs['Base Color'])

        if bump_str > 0:
            nmap_im = pack_image(key + '_normal', height_to_normal(height, bump_str), 'Non-Color')
            ntex = nt.nodes.new('ShaderNodeTexImage')
            ntex.image = nmap_im
            ntex.location = (-480, -100)
            nmap = nt.nodes.new('ShaderNodeNormalMap')
            nmap.location = (-190, -100)
            nmap.inputs['Strength'].default_value = 0.65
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


def box(mat_key, x, y, z, w, d, h, bev=0.012, rx=0.0, ry=0.0, rz=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * h))
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    o = link(mat_key, data)
    o.location = (x, y, z)
    o.rotation_euler = (rx, ry, rz)
    o.data.materials.append(material(mat_key))
    if bev > 0 and level < 2:
        b = o.modifiers.new('Bev', 'BEVEL')
        b.width = min(bev, w * 0.36, d * 0.36, h * 0.36)
        b.segments = 3 if level == 0 else 1
        b.harden_normals = False
    for p in data.polygons:
        p.use_smooth = (bev > 0.018 and level == 0)
    return o


def cyl(mat_key, x, y, z, r, h, axis='Z', segs=None, r2=None, bev=0.004):
    segs = segs or [28, 14, 8][level]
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
    if bev > 0 and level < 2:
        b = o.modifiers.new('Bev', 'BEVEL')
        b.width = min(bev, r * 0.25, h * 0.25)
        b.segments = 2 if level == 0 else 1
    return o


def sphere(mat_key, x, y, z, sx, sy, sz, subdiv=None):
    subdiv = subdiv if subdiv is not None else [2, 1, 0][level]
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:
        p.use_smooth = True
    o = link(mat_key, data)
    o.location = (x, y, z)
    o.data.materials.append(material(mat_key))
    return o


def four_legs(mat_key, w, d, h, r=0.025, splay=0.0):
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * w * 0.5, sy * d * 0.5
            o = cyl(mat_key, x, y, h * 0.5, r * 0.85, h, r2=r, bev=0.002)
            if splay:
                o.rotation_euler = (-sy * splay, sx * splay, 0)


# --- Builders 01..40 ---

def sofa():
    group('Frame')
    four_legs('oak', 1.98, 0.72, 0.14, 0.032, 0.08)
    box('oak', 0, 0, 0.17, 2.12, 0.84, 0.07, 0.01)
    box('fabric', 0, 0.0, 0.26, 2.12, 0.84, 0.13, 0.028)
    for sx in (-0.98, 0.98):
        box('fabric', sx, 0.0, 0.49, 0.18, 0.84, 0.38, 0.045)
    box('fabric', 0, 0.34, 0.58, 2.12, 0.16, 0.54, 0.045)
    proxy(0, 0, 0.43, 2.16, 0.88, 0.86)

    group('Cushions', (0, -0.04, 0.42))
    for i in (-1, 0, 1):
        box('fabric', i * 0.60, -0.04, 0.39, 0.58, 0.68, 0.15, 0.045)
        box('fabric', i * 0.60, 0.22, 0.64, 0.58, 0.18, 0.40, 0.055, rx=-0.16)
    if level < 2:
        for sx in (-0.74, 0.74):
            box('fabric_warm', sx, 0.04, 0.54, 0.34, 0.12, 0.34, 0.048, rx=-0.35, rz=sx * 0.45)


def armchair():
    group('Frame')
    four_legs('walnut', 0.68, 0.64, 0.18, 0.026, 0.10)
    box('fabric_green', 0, 0, 0.26, 0.78, 0.76, 0.14, 0.032)
    for sx in (-0.33, 0.33):
        box('fabric_green', sx, 0, 0.48, 0.12, 0.74, 0.32, 0.035)
    box('fabric_green', 0, 0.30, 0.57, 0.78, 0.14, 0.52, 0.042, rx=-0.12)
    proxy(0, 0, 0.42, 0.80, 0.78, 0.84)

    group('Cushion', (0, -0.02, 0.42))
    box('fabric_green', 0, -0.03, 0.39, 0.54, 0.62, 0.14, 0.042)
    box('fabric_warm', 0, 0.14, 0.56, 0.34, 0.12, 0.30, 0.045, rx=-0.32)


def coffee_table():
    group('Base')
    four_legs('metal', 1.06, 0.50, 0.42, 0.018)
    for sy in (-0.25, 0.25):
        box('metal', 0, sy, 0.14, 1.08, 0.024, 0.024, 0.004)
    for sx in (-0.53, 0.53):
        box('metal', sx, 0, 0.14, 0.024, 0.52, 0.024, 0.004)
    box('oak', 0, 0, 0.155, 1.04, 0.48, 0.025, 0.006)
    proxy(0, 0, 0.22, 1.22, 0.64, 0.44)

    group('Top', (0, 0, 0.44))
    box('oak', 0, 0, 0.435, 1.20, 0.62, 0.042, 0.012)
    if level == 0:
        cyl('ceramic', -0.25, -0.04, 0.48, 0.08, 0.05, bev=0.008)
        box('book_blue', 0.26, 0.06, 0.472, 0.24, 0.18, 0.032, 0.004, rz=0.18)


def tv_stand():
    group('Cabinet')
    four_legs('oak', 1.54, 0.34, 0.16, 0.024)
    box('walnut', 0, 0, 0.36, 1.68, 0.44, 0.40, 0.01)
    for sx in (-0.54, 0.54):
        box('oak', sx, -0.225, 0.36, 0.52, 0.022, 0.32, 0.006)
        box('brass', sx, -0.245, 0.36, 0.14, 0.016, 0.016, 0.004)
    box('metal', 0, -0.215, 0.36, 0.48, 0.02, 0.02, 0.003)
    proxy(0, 0, 0.28, 1.70, 0.46, 0.56)

    group('TV', (0, 0.02, 0.96))
    for sx in (-0.36, 0.36):
        box('metal', sx, 0.02, 0.58, 0.04, 0.22, 0.03, 0.005)
        box('metal', sx, 0.02, 0.64, 0.03, 0.03, 0.12, 0.004)
    box('rubber', 0, 0.02, 1.00, 1.24, 0.045, 0.72, 0.010)
    box('screen_lit', 0, -0.005, 1.00, 1.18, 0.012, 0.66, 0.002)
    proxy(0, 0.02, 0.98, 1.24, 0.14, 0.78)


def floor_lamp():
    group('Stand')
    cyl('metal', 0, 0, 0.02, 0.18, 0.04, bev=0.008)
    cyl('brass', 0, 0, 0.80, 0.016, 1.54, bev=0.002)
    proxy(0, 0, 0.82, 0.38, 0.38, 1.64)

    group('Shade', (0, 0, 1.52))
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=[28, 14, 8][level], radius1=0.24, radius2=0.17, depth=0.34)
    sd = B.data.meshes.new('shade')
    bm.to_mesh(sd)
    bm.free()
    for p in sd.polygons:
        p.use_smooth = (level < 2)
    so = link('shade', sd)
    so.location = (0, 0, 1.52)
    so.data.materials.append(material('shade'))
    sphere('lamp_warm', 0, 0, 1.48, 0.055, 0.055, 0.068, subdiv=1)


def double_bed():
    group('Frame')
    four_legs('walnut', 1.58, 1.98, 0.20, 0.038)
    box('walnut', 0, 0, 0.26, 1.70, 2.08, 0.16, 0.012)
    box('walnut', 0, 1.02, 0.68, 1.76, 0.08, 0.96, 0.02)
    box('fabric_cream', 0, 0.96, 0.72, 1.58, 0.06, 0.62, 0.03)
    proxy(0, 0, 0.36, 1.76, 2.12, 0.72)

    group('Bedding', (0, -0.04, 0.48))
    box('cream', 0, -0.02, 0.44, 1.58, 1.94, 0.22, 0.045)
    box('fabric', 0, -0.22, 0.50, 1.64, 1.48, 0.20, 0.055)
    for sx in (-0.42, 0.42):
        box('white', sx, 0.70, 0.62, 0.62, 0.36, 0.15, 0.055, rx=0.22)
        if level < 2:
            box('fabric_warm', sx, 0.52, 0.63, 0.40, 0.14, 0.22, 0.042, rx=0.38)


def nightstand():
    group('Body')
    four_legs('oak', 0.42, 0.34, 0.16, 0.020)
    box('oak', 0, 0, 0.36, 0.48, 0.40, 0.42, 0.012)
    for z in (0.28, 0.44):
        box('white', 0, -0.205, z, 0.42, 0.02, 0.14, 0.005)
        cyl('brass', 0, -0.225, z, 0.016, 0.02, 'Y', bev=0.003)
    proxy(0, 0, 0.28, 0.50, 0.42, 0.56)

    group('Lamp', (0, 0.02, 0.74))
    cyl('ceramic', 0, 0.02, 0.66, 0.085, 0.18, r2=0.06, bev=0.012)
    cyl('shade', 0, 0.02, 0.84, 0.14, 0.20, r2=0.10, bev=0.004)
    sphere('lamp_warm', 0, 0.02, 0.80, 0.04, 0.04, 0.048, subdiv=1)


def wardrobe():
    group('Cabinet')
    box('walnut', 0, 0, 0.05, 1.38, 0.58, 0.10, 0.006)
    box('oak', 0, 0.02, 1.08, 1.36, 0.56, 1.98, 0.012)
    box('walnut', 0, 0, 2.09, 1.44, 0.62, 0.06, 0.010)
    proxy(0, 0, 1.06, 1.44, 0.62, 2.12)

    group('Doors', (0, -0.27, 1.08))
    for sx in (-1, 1):
        box('oak', sx * 0.33, -0.275, 1.08, 0.64, 0.032, 1.88, 0.008)
        box('brass', sx * 0.06, -0.305, 1.06, 0.018, 0.028, 0.24, 0.005)


def dresser():
    group('Body')
    four_legs('walnut', 1.08, 0.38, 0.14, 0.024)
    box('walnut', 0, 0, 0.52, 1.18, 0.46, 0.78, 0.012)
    box('oak', 0, 0, 0.92, 1.22, 0.50, 0.04, 0.010)
    proxy(0, 0, 0.47, 1.22, 0.50, 0.94)

    group('Drawers', (0, -0.23, 0.52))
    for z in (0.28, 0.52, 0.76):
        box('cream', 0, -0.235, z, 1.10, 0.025, 0.21, 0.006)
        for sx in (-0.32, 0.32):
            box('brass', sx, -0.26, z, 0.12, 0.02, 0.016, 0.004)


def desk_chair():
    group('Base')
    cyl('chrome', 0, 0, 0.26, 0.028, 0.36, bev=0.003)
    for i in range(5):
        a = 2 * pi * i / 5
        o = box('metal', cos(a) * 0.17, sin(a) * 0.17, 0.09, 0.34, 0.04, 0.035, 0.008, rz=a)
        cyl('rubber', cos(a) * 0.31, sin(a) * 0.31, 0.035, 0.032, 0.036, 'Y', bev=0.004)
    proxy(0, 0, 0.48, 0.64, 0.64, 0.96)

    group('Seat', (0, 0, 0.48))
    box('leather_dark', 0, -0.02, 0.46, 0.52, 0.50, 0.09, 0.03)
    box('leather_dark', 0, 0.23, 0.78, 0.48, 0.08, 0.56, 0.03, rx=-0.10)
    for sx in (-0.28, 0.28):
        box('metal', sx, 0.0, 0.58, 0.03, 0.04, 0.22, 0.006)
        box('rubber', sx, -0.02, 0.69, 0.07, 0.30, 0.035, 0.01)


def fridge():
    group('Cabinet')
    box('steel', 0, 0.02, 0.92, 0.84, 0.72, 1.84, 0.02)
    box('metal', 0, 0.39, 0.88, 0.72, 0.03, 1.56, 0.005)
    proxy(0, 0, 0.92, 0.86, 0.78, 1.84)

    group('Doors', (0, -0.35, 0.92))
    box('steel', 0, -0.355, 1.48, 0.82, 0.055, 0.64, 0.018)
    box('steel', 0, -0.355, 0.60, 0.82, 0.055, 1.06, 0.018)
    box('chrome', -0.32, -0.415, 1.38, 0.028, 0.048, 0.34, 0.008)
    box('chrome', -0.32, -0.415, 0.82, 0.028, 0.048, 0.46, 0.008)


def stove():
    group('Body')
    box('steel', 0, 0, 0.45, 0.76, 0.64, 0.88, 0.014)
    box('metal', 0, 0.29, 0.96, 0.76, 0.06, 0.16, 0.008)
    for x in (-0.20, 0.20):
        for y in (-0.14, 0.12):
            cyl('metal', x, y, 0.90, 0.11, 0.02, bev=0.004)
            cyl('rubber', x, y, 0.915, 0.05, 0.012, bev=0.003)
    for i in range(4):
        cyl('chrome', -0.24 + i * 0.16, -0.33, 0.82, 0.022, 0.032, 'Y', bev=0.004)
    proxy(0, 0, 0.48, 0.78, 0.68, 0.96)

    group('OvenDoor', (0, -0.33, 0.42))
    box('steel', 0, -0.335, 0.42, 0.72, 0.035, 0.56, 0.01)
    box('dark_glass', 0, -0.354, 0.44, 0.54, 0.012, 0.34, 0.004)
    box('chrome', 0, -0.38, 0.66, 0.56, 0.024, 0.024, 0.005)


def kitchen_counter():
    group('Cabinet')
    box('oak', 0, 0, 0.42, 1.56, 0.62, 0.84, 0.01)
    for sx in (-0.38, 0.38):
        box('white', sx, -0.318, 0.42, 0.72, 0.024, 0.68, 0.006)
        box('chrome', sx - 0.24 * (1 if sx > 0 else -1), -0.34, 0.56, 0.02, 0.025, 0.14, 0.004)
    proxy(0, 0, 0.44, 1.60, 0.66, 0.88)

    group('CounterTop', (0, 0, 0.86))
    box('marble', 0, 0, 0.865, 1.60, 0.66, 0.05, 0.008)
    box('metal', -0.22, 0.0, 0.892, 0.58, 0.42, 0.02, 0.005)
    cyl('chrome', -0.22, 0.22, 1.02, 0.018, 0.24, bev=0.003)
    box('chrome', -0.22, 0.14, 1.13, 0.028, 0.18, 0.026, 0.006)


def microwave():
    group('Body')
    box('steel', 0, 0, 0.16, 0.54, 0.38, 0.32, 0.016)
    box('metal', 0.21, -0.195, 0.16, 0.10, 0.018, 0.27, 0.003)
    for i in range(3):
        cyl('chrome', 0.21, -0.208, 0.22 - i * 0.06, 0.014, 0.016, 'Y', bev=0.002)
    proxy(0, 0, 0.16, 0.56, 0.42, 0.32)

    group('Door', (-0.06, -0.19, 0.16))
    box('rubber', -0.06, -0.195, 0.16, 0.38, 0.025, 0.27, 0.006)
    box('dark_glass', -0.06, -0.21, 0.16, 0.30, 0.01, 0.19, 0.002)
    box('chrome', 0.11, -0.228, 0.16, 0.018, 0.024, 0.18, 0.004)


def dining_table():
    group('Legs')
    four_legs('oak', 1.62, 0.78, 0.73, 0.036, 0.04)
    for sy in (-0.39, 0.39):
        box('oak', 0, sy, 0.68, 1.62, 0.04, 0.08, 0.006)
    proxy(0, 0, 0.38, 1.82, 0.94, 0.76)

    group('TableTop', (0, 0, 0.75))
    box('ash', 0, 0, 0.745, 1.80, 0.92, 0.048, 0.014)


def dining_chair():
    group('Frame')
    four_legs('oak', 0.40, 0.40, 0.44, 0.020, 0.05)
    for sx in (-0.20, 0.20):
        box('oak', sx, 0.20, 0.68, 0.034, 0.034, 0.48, 0.006, rx=-0.10)
    box('oak', 0, 0.22, 0.84, 0.44, 0.032, 0.16, 0.010, rx=-0.10)
    proxy(0, 0, 0.46, 0.48, 0.50, 0.92)

    group('Seat', (0, 0, 0.45))
    box('fabric_warm', 0, -0.01, 0.455, 0.44, 0.44, 0.055, 0.020)


def bar_stool():
    group('Frame')
    four_legs('metal', 0.36, 0.36, 0.72, 0.015, 0.08)
    for i in range(4):
        a = i * pi * 0.5
        box('chrome', cos(a) * 0.16, sin(a) * 0.16, 0.26, 0.02 if i % 2 == 0 else 0.32, 0.32 if i % 2 == 0 else 0.02, 0.02, 0.004)
    proxy(0, 0, 0.38, 0.42, 0.42, 0.76)

    group('Seat', (0, 0, 0.74))
    cyl('leather', 0, 0, 0.74, 0.19, 0.068, bev=0.02)


def sideboard():
    group('Body')
    four_legs('walnut', 1.48, 0.36, 0.18, 0.026)
    box('walnut', 0, 0, 0.50, 1.60, 0.46, 0.64, 0.012)
    box('oak', 0, 0, 0.83, 1.64, 0.48, 0.038, 0.010)
    proxy(0, 0, 0.42, 1.64, 0.48, 0.85)

    group('Fronts', (0, -0.23, 0.50))
    for sx in (-0.54, 0.54):
        box('oak', sx, -0.235, 0.50, 0.48, 0.025, 0.56, 0.006)
        box('brass', sx - (0.16 if sx > 0 else -0.16), -0.26, 0.54, 0.018, 0.022, 0.14, 0.004)
    for z in (0.36, 0.64):
        box('cream', 0, -0.235, z, 0.48, 0.025, 0.24, 0.006)
        box('brass', 0, -0.26, z, 0.12, 0.022, 0.018, 0.004)


def bookshelf():
    rng = np.random.default_rng(1901 + seed_arg)
    group('Frame')
    for sx in (-0.48, 0.48):
        box('walnut', sx, 0, 0.96, 0.04, 0.34, 1.92, 0.006)
    box('walnut', 0, 0.16, 0.96, 0.96, 0.02, 1.90, 0.003)
    for z in (0.04, 0.48, 0.86, 1.24, 1.60):
        box('oak', 0, 0, z, 0.94, 0.33, 0.032, 0.005)
    box('oak', 0, 0, 1.935, 1.01, 0.35, 0.036, 0.006)
    proxy(0, 0, 0.96, 1.02, 0.36, 1.92)

    group('Books', (0, -0.02, 0.96))
    cols = ['book_red', 'book_blue', 'book_green', 'book_gold', 'cream']
    for z in (0.496, 0.876, 1.256, 1.616):
        x = -0.40
        while x < 0.36:
            bw = float(rng.uniform(0.038, 0.068))
            bh = float(rng.uniform(0.20, 0.29))
            if level == 2 and rng.random() > 0.5:
                x += bw + 0.04
                continue
            box(cols[int(rng.integers(0, len(cols)))], x, -0.02, z + bh * 0.5, bw, 0.20, bh, 0.004)
            x += bw + float(rng.uniform(0.005, 0.024))


def rug():
    group('Mat')
    box('rug', 0, 0, 0.014, 2.40, 1.65, 0.026, 0.008)
    proxy(0, 0, 0.02, 2.42, 1.66, 0.04)

    group('Border', (0, 0, 0.015))
    for sx in (-1.22, 1.22):
        cnt = [18, 9, 4][level]
        for i in range(cnt):
            y = -0.76 + 1.52 * (i / max(1, cnt - 1))
            box('rug_accent', sx, y, 0.008, 0.06, 0.025, 0.012, 0.002)


def toilet():
    group('Bowl')
    cyl('ceramic', 0, -0.10, 0.19, 0.17, 0.36, r2=0.19, bev=0.018)
    cyl('ceramic', 0, -0.16, 0.39, 0.20, 0.09, bev=0.025)
    box('ceramic', 0, 0.18, 0.52, 0.38, 0.20, 0.56, 0.025)
    cyl('chrome', 0, 0.18, 0.81, 0.032, 0.024, bev=0.004)
    proxy(0, 0, 0.41, 0.42, 0.68, 0.82)

    group('Lid', (0, 0.05, 0.44))
    cyl('white', 0, -0.16, 0.445, 0.195, 0.032, bev=0.01)


def sink_vanity():
    group('Cabinet')
    box('white', 0, 0, 0.38, 0.86, 0.50, 0.76, 0.012)
    box('marble', 0, 0, 0.78, 0.90, 0.54, 0.048, 0.010)
    cyl('ceramic', 0, -0.02, 0.84, 0.21, 0.10, bev=0.02)
    cyl('chrome', 0, 0.18, 0.92, 0.016, 0.22, bev=0.003)
    proxy(0, 0, 0.42, 0.90, 0.54, 0.84)

    group('Mirror', (0, 0.22, 1.48))
    box('walnut', 0, 0.24, 1.48, 0.76, 0.04, 0.92, 0.008)
    box('chrome', 0, 0.218, 1.48, 0.68, 0.01, 0.84, 0.002)


def bathtub():
    group('Tub')
    box('ceramic', 0, 0, 0.30, 1.66, 0.80, 0.56, 0.11)
    box('dark_glass', 0, 0, 0.55, 1.44, 0.60, 0.08, 0.06)
    proxy(0, 0, 0.30, 1.68, 0.82, 0.60)

    group('Faucet', (0.72, 0, 0.68))
    cyl('chrome', 0.84, 0, 0.46, 0.022, 0.90, bev=0.003)
    box('chrome', 0.74, 0, 0.90, 0.22, 0.032, 0.03, 0.006)
    cyl('chrome', 0.58, 0, 0.57, 0.038, 0.02, bev=0.003)


def shower_stall():
    group('Tray')
    box('ceramic', 0, 0, 0.06, 0.98, 0.98, 0.12, 0.018)
    for x in (-0.48, 0.48):
        for y in (-0.48, 0.48):
            box('chrome', x, y, 1.06, 0.03, 0.03, 1.92, 0.004)
    cyl('chrome', 0.0, 0.44, 1.24, 0.014, 1.20, bev=0.002)
    cyl('chrome', 0.0, 0.28, 1.84, 0.09, 0.024, bev=0.004)
    proxy(0, 0, 1.02, 1.02, 1.02, 2.04)

    group('Glass', (0, -0.46, 1.06))
    box('glass', 0, -0.47, 1.06, 0.92, 0.018, 1.88, 0.002)
    box('glass', -0.47, 0, 1.06, 0.018, 0.92, 1.88, 0.002)
    box('chrome', 0.34, -0.49, 1.02, 0.022, 0.04, 0.30, 0.004)


def washer():
    group('Body')
    box('white', 0, 0, 0.44, 0.62, 0.60, 0.86, 0.022)
    box('cabinet_gray', 0, -0.302, 0.78, 0.56, 0.015, 0.14, 0.004)
    cyl('chrome', 0.14, -0.315, 0.78, 0.028, 0.024, 'Y', bev=0.004)
    proxy(0, 0, 0.44, 0.64, 0.64, 0.88)

    group('Door', (0, -0.30, 0.40))
    cyl('chrome', 0, -0.308, 0.40, 0.22, 0.045, 'Y', bev=0.01)
    cyl('dark_glass', 0, -0.332, 0.40, 0.17, 0.02, 'Y', bev=0.004)


def office_desk():
    group('Frame')
    for sx in (-0.70, 0.70):
        box('metal', sx, 0, 0.36, 0.045, 0.66, 0.72, 0.006)
    box('metal', 0, 0.28, 0.52, 1.38, 0.03, 0.28, 0.004)
    box('cabinet_gray', 0.48, 0, 0.34, 0.38, 0.60, 0.66, 0.01)
    for z in (0.18, 0.40, 0.58):
        box('steel', 0.48, -0.306, z, 0.34, 0.02, 0.16, 0.004)
    proxy(0, 0, 0.38, 1.56, 0.74, 0.76)

    group('Top', (0, 0, 0.74))
    box('oak', 0, 0, 0.738, 1.54, 0.74, 0.038, 0.01)


def monitor_set():
    group('Peripherals')
    box('rubber', -0.06, -0.14, 0.016, 0.44, 0.16, 0.024, 0.005)
    box('metal', 0.28, -0.14, 0.018, 0.07, 0.12, 0.032, 0.012)
    proxy(0, 0, 0.24, 1.16, 0.38, 0.48)

    group('Screens', (0, 0.08, 0.28))
    for sx, rz in ((-0.31, 0.16), (0.31, -0.16)):
        box('metal', sx, 0.08, 0.012, 0.20, 0.18, 0.018, 0.004)
        box('metal', sx, 0.12, 0.18, 0.04, 0.04, 0.32, 0.004)
        box('rubber', sx, 0.08, 0.32, 0.58, 0.032, 0.34, 0.008, rz=rz)
        box('screen_lit', sx, 0.062, 0.32, 0.54, 0.01, 0.30, 0.002, rz=rz)


def file_cabinet():
    group('Cabinet')
    box('cabinet_gray', 0, 0, 0.66, 0.48, 0.62, 1.32, 0.012)
    proxy(0, 0, 0.66, 0.50, 0.66, 1.32)

    group('Drawers', (0, -0.31, 0.66))
    for i in range(4):
        z = 0.20 + i * 0.30
        box('steel', 0, -0.316, z, 0.43, 0.022, 0.27, 0.005)
        box('chrome', 0, -0.336, z + 0.04, 0.12, 0.016, 0.02, 0.004)
        box('white', 0, -0.332, z - 0.03, 0.08, 0.008, 0.045, 0.001)


def meeting_table():
    group('Legs')
    for sx in (-0.98, 0.98):
        box('metal', sx, 0, 0.025, 0.14, 0.92, 0.05, 0.006)
        box('metal', sx, 0, 0.38, 0.10, 0.54, 0.68, 0.008)
    box('metal', 0, 0, 0.46, 1.92, 0.08, 0.08, 0.006)
    proxy(0, 0, 0.38, 2.64, 1.18, 0.76)

    group('Top', (0, 0, 0.74))
    box('walnut', 0, 0, 0.738, 2.60, 1.16, 0.05, 0.016)
    box('metal', 0, 0, 0.766, 0.62, 0.12, 0.01, 0.003)


def whiteboard():
    group('Frame')
    for sx in (-0.72, 0.72):
        box('steel', sx, 0, 0.06, 0.05, 0.58, 0.04, 0.006)
        cyl('rubber', sx, -0.24, 0.025, 0.028, 0.028, 'Y', bev=0.003)
        cyl('rubber', sx, 0.24, 0.025, 0.028, 0.028, 'Y', bev=0.003)
        box('steel', sx, 0, 0.92, 0.04, 0.04, 1.72, 0.006)
    box('steel', 0, -0.05, 0.78, 1.44, 0.09, 0.024, 0.004)
    proxy(0, 0, 0.92, 1.54, 0.60, 1.84)

    group('Board', (0, 0, 1.30))
    box('steel', 0, 0, 1.30, 1.48, 0.04, 1.00, 0.008)
    box('white', 0, -0.022, 1.30, 1.40, 0.01, 0.92, 0.002)
    box('orange', -0.22, -0.06, 0.808, 0.12, 0.05, 0.032, 0.005)


def store_shelf():
    rng = np.random.default_rng(3101 + seed_arg)
    group('Rack')
    for sx in (-0.64, 0.64):
        for sy in (-0.24, 0.24):
            box('steel', sx, sy, 0.90, 0.04, 0.04, 1.80, 0.004)
    for z in (0.14, 0.54, 0.94, 1.34, 1.74):
        box('white', 0, 0, z, 1.30, 0.48, 0.032, 0.004)
    proxy(0, 0, 0.90, 1.34, 0.52, 1.80)

    group('Goods', (0, 0, 0.94))
    cols = ['orange', 'blue', 'teal', 'book_red', 'book_gold']
    for z in (0.156, 0.556, 0.956, 1.356):
        cnt = [6, 4, 2][level]
        for i in range(cnt):
            x = -0.50 + 1.00 * (i / max(1, cnt - 1))
            box(cols[int(rng.integers(0, len(cols)))], x, -0.02, z + 0.11, 0.13, 0.22, 0.22, 0.008)


def cash_register():
    group('Counter')
    box('oak', 0, 0, 0.44, 1.56, 0.64, 0.88, 0.012)
    box('marble', 0, 0, 0.90, 1.62, 0.70, 0.048, 0.01)
    proxy(0, 0, 0.46, 1.62, 0.70, 0.92)

    group('Register', (-0.18, -0.02, 1.08))
    box('rubber', -0.18, -0.02, 0.97, 0.42, 0.36, 0.09, 0.008)
    box('metal', -0.18, 0.04, 1.12, 0.05, 0.05, 0.22, 0.004)
    box('rubber', -0.18, 0.0, 1.24, 0.34, 0.04, 0.24, 0.006, rx=0.22)
    box('screen_lit', -0.18, -0.022, 1.24, 0.30, 0.01, 0.20, 0.002, rx=0.22)


def cooler_fridge():
    group('Cabinet')
    # Hollow insulated shell so shelves, drinks & LED strip are visible through glass door!
    box('white', 0, 0.33, 1.02, 1.06, 0.08, 2.04, 0.012)          # back wall
    box('white', -0.49, 0.02, 1.02, 0.08, 0.70, 2.04, 0.012)      # left wall
    box('white', 0.49, 0.02, 1.02, 0.08, 0.70, 2.04, 0.012)       # right wall
    box('white', 0, 0.02, 1.98, 1.06, 0.70, 0.12, 0.014)          # top cap
    box('white', 0, 0.02, 0.12, 1.06, 0.70, 0.24, 0.014)          # bottom compressor base
    box('lamp_cool', 0, -0.10, 1.90, 0.84, 0.14, 0.032, 0.004)
    for z in (0.50, 0.92, 1.34, 1.72):
        box('steel', 0, 0.02, z, 0.90, 0.56, 0.022, 0.003)
        if level < 2:
            for i in range(4):
                cyl(['teal', 'orange', 'blue', 'book_red'][i], -0.30 + i * 0.20, -0.06, z + 0.11, 0.052, 0.20, bev=0.006)
    proxy(0, 0, 1.02, 1.08, 0.74, 2.04)

    group('GlassDoor', (0, -0.34, 1.02))
    box('metal', 0, -0.34, 1.94, 0.98, 0.04, 0.07, 0.006)
    box('metal', 0, -0.34, 0.22, 0.98, 0.04, 0.07, 0.006)
    for sx in (-0.46, 0.46):
        box('metal', sx, -0.34, 1.08, 0.05, 0.04, 1.76, 0.006)
    box('glass', 0, -0.34, 1.08, 0.88, 0.016, 1.66, 0.002)
    box('chrome', 0.40, -0.375, 1.06, 0.022, 0.036, 0.36, 0.005)


def cafe_counter():
    group('Counter')
    box('walnut', 0, 0, 0.46, 2.00, 0.72, 0.92, 0.014)
    box('marble', 0, 0, 0.94, 2.08, 0.78, 0.048, 0.010)
    for sx in (-0.82, 0.0, 0.82):
        box('metal', sx, -0.26, 1.01, 0.04, 0.06, 0.11, 0.004)
    box('oak', 0, -0.26, 1.08, 2.04, 0.24, 0.04, 0.008)
    proxy(0, 0, 0.50, 2.08, 0.78, 1.00)

    group('Espresso', (-0.34, 0.06, 1.18))
    box('steel', -0.34, 0.06, 1.18, 0.52, 0.38, 0.44, 0.016)
    box('metal', -0.34, -0.14, 1.10, 0.42, 0.08, 0.06, 0.005)
    for sx in (-0.44, -0.24):
        cyl('ceramic', sx, -0.14, 1.02, 0.036, 0.08, bev=0.005)
    box('lamp_warm', 0.45, 0.04, 1.06, 0.38, 0.28, 0.16, 0.012)


def booth_seat():
    group('Seats')
    for sx in (-0.72, 0.72):
        box('walnut', sx, 0, 0.18, 0.52, 1.24, 0.36, 0.01)
        box('leather_red', sx, 0, 0.41, 0.56, 1.22, 0.12, 0.032)
        bx = sx + (0.22 if sx > 0 else -0.22)
        box('leather_red', bx, 0, 0.74, 0.16, 1.22, 0.62, 0.038)
    proxy(0, 0, 0.50, 2.04, 1.28, 1.00)

    group('Table', (0, 0, 0.72))
    box('metal', 0, 0, 0.025, 0.42, 0.42, 0.05, 0.008)
    cyl('metal', 0, 0, 0.38, 0.048, 0.68, bev=0.004)
    box('ash', 0, 0, 0.73, 0.78, 1.22, 0.045, 0.014)


def potted_plant():
    rng = np.random.default_rng(3601 + seed_arg)
    group('Pot')
    cyl('terracotta', 0, 0, 0.20, 0.17, 0.40, r2=0.22, bev=0.012)
    cyl('terracotta', 0, 0, 0.38, 0.24, 0.055, bev=0.01)
    cyl('soil', 0, 0, 0.402, 0.21, 0.026, bev=0.004)
    proxy(0, 0, 0.46, 0.56, 0.56, 0.92)

    group('Foliage', (0, 0, 0.64))
    cnt = [13, 8, 4][level]
    for i in range(cnt):
        a = 2 * pi * i / cnt + float(rng.uniform(-0.18, 0.18))
        r0 = float(rng.uniform(0.0, 0.05))
        reach = float(rng.uniform(0.24, 0.44))
        zh = float(rng.uniform(0.68, 0.98))
        dx, dy = cos(a), sin(a)
        p0 = Vector((dx * r0, dy * r0, 0.39))
        p1 = Vector((dx * reach, dy * reach, zh))
        dv = p1 - p0
        stem = cyl('leaf', *((p0 + p1) * 0.5), 0.009, dv.length, segs=6, bev=0.0)
        stem.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler()
        lf = sphere('leaf' if i % 2 else 'leaf_hi', p1.x, p1.y, p1.z, 0.13, 0.078, 0.016, subdiv=[1, 0, 0][level])
        lf.rotation_euler = (0.28 * (-dy), 0.28 * dx, a)


def ceiling_fan():
    group('Mount')
    cyl('steel', 0, 0, 0.03, 0.11, 0.06, bev=0.008)
    cyl('brass', 0, 0, 0.24, 0.02, 0.40, bev=0.003)
    cyl('steel', 0, 0, 0.44, 0.16, 0.10, bev=0.018)
    sphere('lamp_warm', 0, 0, 0.52, 0.13, 0.13, 0.08, subdiv=1)
    proxy(0, 0, 0.30, 1.32, 1.32, 0.60)

    group('Blades', (0, 0, 0.44))
    for i in range(5):
        a = 2 * pi * i / 5
        box('oak', cos(a) * 0.40, sin(a) * 0.40, 0.44, 0.56, 0.13, 0.016, 0.005, rx=0.12, rz=a)


def cardboard_boxes():
    group('LowerBoxes')
    box('cardboard', -0.22, 0.04, 0.22, 0.54, 0.44, 0.44, 0.008, rz=0.08)
    box('tape', -0.22, 0.04, 0.442, 0.54, 0.06, 0.008, 0.001, rz=0.08)
    box('cardboard', 0.30, -0.06, 0.16, 0.40, 0.36, 0.32, 0.008, rz=-0.18)
    box('tape', 0.30, -0.06, 0.322, 0.40, 0.05, 0.008, 0.001, rz=-0.18)
    proxy(0, 0, 0.22, 1.06, 0.52, 0.44)

    group('TopBox', (-0.18, 0.02, 0.58))
    box('cardboard', -0.18, 0.02, 0.58, 0.38, 0.32, 0.28, 0.008, rz=0.32)
    box('tape', -0.18, 0.02, 0.722, 0.38, 0.05, 0.008, 0.001, rz=0.32)


def trash_bin_indoor():
    group('Body')
    cyl('steel', 0, 0, 0.24, 0.16, 0.48, r2=0.175, bev=0.008)
    box('rubber', 0, -0.18, 0.04, 0.12, 0.08, 0.028, 0.006)
    proxy(0, 0, 0.26, 0.36, 0.40, 0.52)

    group('Lid', (0, 0.14, 0.49))
    cyl('chrome', 0, 0, 0.495, 0.18, 0.045, bev=0.012)


def wall_clock():
    group('Clock')
    cyl('walnut', -0.44, 0, 0.42, 0.21, 0.055, 'Y', bev=0.01)
    cyl('white', -0.44, -0.026, 0.42, 0.18, 0.012, 'Y', bev=0.002)
    box('metal', -0.44, -0.036, 0.47, 0.014, 0.008, 0.12, 0.002)
    box('metal', -0.39, -0.036, 0.42, 0.09, 0.008, 0.014, 0.002)
    proxy(-0.44, 0, 0.42, 0.44, 0.08, 0.44)

    group('Painting', (0.34, 0, 0.42))
    box('walnut', 0.34, 0, 0.42, 0.72, 0.045, 0.54, 0.008)
    box('cream', 0.34, -0.022, 0.42, 0.62, 0.012, 0.44, 0.002)
    box('teal', 0.22, -0.029, 0.48, 0.24, 0.008, 0.18, 0.002)
    box('orange', 0.44, -0.029, 0.36, 0.22, 0.008, 0.16, 0.002)
    proxy(0.34, 0, 0.42, 0.74, 0.06, 0.56)


BUILDERS = {
    1: sofa, 2: armchair, 3: coffee_table, 4: tv_stand, 5: floor_lamp,
    6: double_bed, 7: nightstand, 8: wardrobe, 9: dresser, 10: desk_chair,
    11: fridge, 12: stove, 13: kitchen_counter, 14: microwave, 15: dining_table,
    16: dining_chair, 17: bar_stool, 18: sideboard, 19: bookshelf, 20: rug,
    21: toilet, 22: sink_vanity, 23: bathtub, 24: shower_stall, 25: washer,
    26: office_desk, 27: monitor_set, 28: file_cabinet, 29: meeting_table, 30: whiteboard,
    31: store_shelf, 32: cash_register, 33: cooler_fridge, 34: cafe_counter, 35: booth_seat,
    36: potted_plant, 37: ceiling_fan, 38: cardboard_boxes, 39: trash_bin_indoor, 40: wall_clock,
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
        seen = hull if hull else [(0, 0, 0.25, 0.5, 0.5, 0.5)]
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
                uv.data[j].uv = (v[1 if ax == 0 else 0] * 1.1, v[1 if ax == 2 else 2] * 1.1)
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
    bg[0].default_value = (0.62, 0.60, 0.56, 1.0)
    bg[1].default_value = 0.68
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
        ((-0.88, -0.98, 1.38), 1.4, 0.72, 42.0, (1.0, 0.92, 0.80)),
        ((0.68, 0.72, 0.92), 1.15, 0.48, 22.0, (0.80, 0.90, 1.0)),
        ((1.02, -0.58, 0.64), 0.95, 0.42, 13.0, (0.84, 0.92, 1.0)),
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
    elev = 1.15 if idx == 20 else 0.16 if idx == 40 else 0.42
    direction = Vector((-0.52 if night else 0.46, -1.0, elev))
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
        W, H = (840, 660) if w > h * 1.18 else (672, 840) if h > w * 1.28 else (760, 760)
    cam.data.ortho_scale = max(w / W, h / H) * max(W, H) * 1.16
    S.render.resolution_x = W
    S.render.resolution_y = H
    if night:
        bg[0].default_value = (0.08, 0.12, 0.20, 1.0)
        bg[1].default_value = 0.22
        lamps[0].energy *= 0.28
        lamps[0].color = (0.58, 0.72, 1.0)
        lamps[1].energy *= 0.36
        lamps[1].color = (0.40, 0.54, 0.86)
        lamps[2].energy *= 0.40
        lamps[2].color = (0.50, 0.66, 0.96)
        for k in ('lamp_warm', 'lamp_cool', 'screen_lit'):
            if k in mats:
                mats[k].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value = 6.5 if k.startswith('lamp_') else 3.8
        if idx in (5, 7, 33, 37):
            pl = B.data.lights.new('WarmPool', 'POINT')
            pl.energy = size * size * (8.5 if idx == 33 else 11.0 if idx == 5 else 6.5)
            pl.color = (0.76, 0.90, 1.0) if idx == 33 else (1.0, 0.78, 0.48)
            pl.shadow_soft_size = size * 0.10
            o = link('WarmPool', pl)
            o.location = (0, -0.05 if idx == 33 else 0, 1.50 if idx == 5 else focus.z + (0.62 if idx == 33 else 0.18))
            if idx in (5, 7) and 'shade' in mats:
                sb = mats['shade'].node_tree.nodes.get('Principled BSDF').inputs
                sb['Emission Color'].default_value = (1.0, 0.80, 0.52, 1.0)
                sb['Emission Strength'].default_value = 1.6


def generate(i):
    global idx, name, out
    idx = i + 1
    name = catalog[i][0]
    suffix = ''
    if tint or seed_arg != 0 or abs(wear - 0.18) > 1e-3:
        suffix = f'alt_{tint or "std"}_w{wear:.2f}_s{seed_arg}'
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
