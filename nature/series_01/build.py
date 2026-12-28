import bpy as B
import bmesh
import json
import math
import sys
import numpy as np
from math import sin, cos, pi, sqrt
from mathutils import Vector, Matrix
from pathlib import Path

base = Path(__file__).resolve().parent
catalog = json.loads((base / 'catalog.json').read_text(encoding='utf8'))
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

seed_arg = int(next((a[5:] for a in args if a.startswith('seed=')), '0'))
season = next((a[7:] for a in args if a.startswith('season=')), 'summer')
age_scale = float(next((a[4:] for a in args if a.startswith('age=')), '1.0'))
draft_mode = 'draft' in args
assert season in ('spring', 'summer', 'autumn', 'winter')
assert 0.45 <= age_scale <= 1.6

C = B.context
C.preferences.filepaths.save_version = 0

PALETTE = {
    'oak_bark': ('4d3b2b', 'bark', 0.88, 0.0),
    'pine_bark': ('553523', 'bark', 0.89, 0.0),
    'birch_bark': ('dcd5c8', 'birch', 0.72, 0.0),
    'dead_bark': ('756d61', 'bark', 0.92, 0.0),
    'palm_bark': ('6f553c', 'palm', 0.86, 0.0),
    'driftwood': ('9a9082', 'drift', 0.90, 0.0),
    'cut_wood': ('b78b56', 'rings', 0.80, 0.0),
    'sakura_bark': ('473532', 'bark', 0.84, 0.0),
    'oak_leaf': ('365924', 'leaf', 0.64, 0.0),
    'oak_leaf_hi': ('4e772d', 'leaf', 0.60, 0.0),
    'young_leaf': ('5a8832', 'leaf', 0.58, 0.0),
    'pine_needle': ('223f26', 'needle', 0.72, 0.0),
    'pine_needle_hi': ('325532', 'needle', 0.68, 0.0),
    'birch_leaf': ('769432', 'leaf', 0.58, 0.0),
    'maple_red': ('9f2d20', 'leaf', 0.62, 0.0),
    'maple_orange': ('bf5920', 'leaf', 0.60, 0.0),
    'maple_gold': ('cf9426', 'leaf', 0.60, 0.0),
    'sakura': ('efb8c8', 'petal', 0.54, 0.0),
    'sakura_deep': ('d9849e', 'petal', 0.56, 0.0),
    'hedge_leaf': ('2c4e22', 'leaf', 0.66, 0.0),
    'bush_leaf': ('3c6129', 'leaf', 0.66, 0.0),
    'palm_leaf': ('3d6928', 'frond', 0.54, 0.0),
    'palm_leaf_hi': ('548036', 'frond', 0.52, 0.0),
    'fern_leaf': ('416d2b', 'frond', 0.58, 0.0),
    'grass': ('4e742b', 'blade', 0.62, 0.0),
    'dry_grass': ('a58c47', 'blade', 0.76, 0.0),
    'reed_stem': ('797d42', 'blade', 0.70, 0.0),
    'reed_plume': ('c6b492', 'moss', 0.90, 0.0),
    'seagrass': ('285e42', 'blade', 0.44, 0.0),
    'clover': ('44772e', 'leaf', 0.60, 0.0),
    'vine_leaf': ('346126', 'leaf', 0.58, 0.0),
    'alpine_needle': ('253c2a', 'needle', 0.76, 0.0),
    'moss': ('456327', 'moss', 0.92, 0.0),
    'granite': ('7f807d', 'rock', 0.86, 0.02),
    'granite_dark': ('555857', 'rock', 0.84, 0.02),
    'slate': ('5e6267', 'strata', 0.80, 0.03),
    'reef': ('404443', 'reef', 0.78, 0.02),
    'sand': ('c7b188', 'sand', 0.90, 0.0),
    'soil': ('453323', 'soil', 0.95, 0.0),
    'concrete': ('9a9993', 'rock', 0.86, 0.0),
    'grate': ('2d3339', 'metal', 0.42, 0.78),
    'coconut': ('654224', 'bark', 0.78, 0.0),
    'shell': ('dfd5c2', 'sand', 0.52, 0.0),
    'flower_yellow': ('e3b936', 'petal', 0.56, 0.0),
    'flower_white': ('ece8dc', 'petal', 0.54, 0.0),
    'flower_violet': ('8a66b8', 'petal', 0.56, 0.0),
    'flower_red': ('c7443b', 'petal', 0.54, 0.0),
    'mushroom_cap': ('a52a21', 'cap', 0.44, 0.0),
    'mushroom_brown': ('825838', 'cap', 0.54, 0.0),
    'mushroom_gill': ('c7b99e', 'soil', 0.82, 0.0),
    'mushroom_stem': ('dcd1b9', 'soil', 0.72, 0.0),
    'cattail_head': ('4d2e1b', 'moss', 0.92, 0.0),
    'leaf_brown': ('784522', 'leaf', 0.78, 0.0),
    'stage': ('5f6660', 'stage', 0.90, 0.0),
}

SEASON_REMAP = {
    'spring': {
        'oak_leaf': '557e2e', 'oak_leaf_hi': '719838',
        'birch_leaf': '83a63a', 'grass': '5a8430',
    },
    'autumn': {
        'oak_leaf': '995c24', 'oak_leaf_hi': 'bc7f2b',
        'birch_leaf': 'caa032', 'grass': '867b38',
        'vine_leaf': '964728',
    },
    'winter': {
        'oak_leaf': '73634e', 'oak_leaf_hi': '86755d',
        'birch_leaf': '847250', 'grass': '877e5d',
        'maple_red': '7a5f49', 'maple_orange': '826b50',
        'maple_gold': '948264', 'sakura': 'b2a8a2',
    },
}

DOUBLE_SIDED_KINDS = {'leaf', 'needle', 'frond', 'petal', 'blade'}


def hex_lin(h):
    return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def tileable_noise(n, freq, rng):
    """Smooth tileable 2D value noise via bilinear upsampling."""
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
    c00 = g[np.ix_(yi, xi)]
    c10 = g[np.ix_(yi, x1)]
    c01 = g[np.ix_(y1, xi)]
    c11 = g[np.ix_(y1, x1)]
    top = c00 * (1.0 - xf) + c10 * xf
    bot = c01 * (1.0 - xf) + c11 * xf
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
            c00 = g[np.ix_(yi, xi)]
            c10 = g[np.ix_(yi, x1)]
            c01 = g[np.ix_(y1, xi)]
            c11 = g[np.ix_(y1, x1)]
            acc += amp * ((c00 * (1 - xf) + c10 * xf) * (1 - yf) + (c01 * (1 - xf) + c11 * xf) * yf)
        norm += amp
        amp *= 0.5
    return (acc / max(norm, 1e-6)) * 2.0 - 1.0


def height_to_normal(height, strength=3.0):
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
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
    if season in SEASON_REMAP and key in SEASON_REMAP[season]:
        h = SEASON_REMAP[season][key]
    col_lin = np.array(hex_lin(h), dtype=np.float32)
    m = B.data.materials.new(key)
    m.use_nodes = True
    if kind in DOUBLE_SIDED_KINDS:
        m.use_backface_culling = False
    nt = m.node_tree
    bs = nt.nodes.get('Principled BSDF').inputs
    bs['Base Color'].default_value = (*col_lin, 1.0)
    m.diffuse_color = (*col_lin, 1.0)
    bs['Metallic'].default_value = metal
    bs['Roughness'].default_value = rough
    if kind in DOUBLE_SIDED_KINDS and 'Subsurface Weight' in bs:
        bs['Subsurface Weight'].default_value = 0.14

    if kind != 'stage':
        n = 256
        rng = np.random.default_rng(701 + idx * 17 + sum(ord(c) for c in key) + seed_arg * 31)
        y, x = np.mgrid[:n, :n] / float(n)
        n_base = fbm(n, [4, 8, 16, 32, 64], rng)
        n_fine = fbm(n, [16, 32, 64], rng)
        img = np.broadcast_to(col_lin, (n, n, 3)).copy()
        height = n_base.copy()
        bump_str = 0.0

        if kind == 'bark':
            furrow = fbm(n, [8, 16, 32, 64], rng, stretch_x=2.4, stretch_y=0.45)
            ridges = -np.abs(furrow) * 0.85 + n_fine * 0.28
            height = ridges
            bump_str = 4.2
            img *= np.clip(0.84 + 0.42 * ridges, 0.28, 1.28)[:, :, None]
            moss_mask = (n_base > 0.34) & (n_fine > 0.08)
            moss_col = np.array(hex_lin('465e29'), dtype=np.float32)
            img[moss_mask] = img[moss_mask] * 0.45 + moss_col * 0.55
        elif kind == 'birch':
            soft = fbm(n, [4, 8, 16, 32], rng, stretch_x=0.6, stretch_y=2.2)
            height = soft * 0.35 + n_fine * 0.18
            bump_str = 2.0
            img *= np.clip(0.95 + 0.14 * soft + 0.06 * n_fine, 0.65, 1.15)[:, :, None]
            for _ in range(44):
                ry = int(rng.integers(0, n))
                rx = int(rng.integers(0, n))
                lw = int(rng.integers(14, 58))
                lh = int(rng.integers(2, 6))
                xs = (np.arange(lw) + rx) % n
                ys = (np.arange(lh) + ry) % n
                img[np.ix_(ys, xs)] = np.array(hex_lin('2c2620')) * (0.72 + 0.36 * rng.random())
                height[np.ix_(ys, xs)] -= 0.45
        elif kind == 'palm':
            rings = np.sin(y * 26.0 * pi + n_base * 0.85)
            fibers = fbm(n, [8, 16, 32], rng, stretch_x=2.2, stretch_y=0.5)
            height = rings * 0.22 + fibers * 0.40
            bump_str = 2.4
            img *= np.clip(0.92 + 0.12 * rings + 0.16 * fibers, 0.56, 1.22)[:, :, None]
        elif kind == 'drift':
            grain = fbm(n, [6, 12, 24, 48], rng, stretch_x=0.45, stretch_y=2.6)
            height = grain
            bump_str = 3.2
            img *= np.clip(0.88 + 0.30 * grain, 0.45, 1.25)[:, :, None]
        elif kind == 'rings':
            dx, dy = x - 0.5, y - 0.5
            rad = np.sqrt(dx * dx + dy * dy)
            ring = np.sin(rad * 110.0 + n_base * 2.2)
            core = np.clip(1.0 - rad * 2.0, 0.0, 1.0)
            height = ring * 0.22 + n_fine * 0.18
            bump_str = 1.6
            img *= np.clip(0.92 + 0.18 * ring - 0.14 * core, 0.42, 1.2)[:, :, None]
        elif kind in ('leaf', 'needle', 'frond', 'petal', 'blade'):
            mod = 0.88 + 0.24 * n_base + 0.14 * n_fine
            if kind == 'blade':
                fib = fbm(n, [8, 24], rng, stretch_x=3.0, stretch_y=0.4)
                mod += 0.12 * fib
                height = fib * 0.5 + n_fine * 0.2
            else:
                height = n_base * 0.35 + n_fine * 0.35
            bump_str = 1.5
            img *= np.clip(mod, 0.48, 1.28)[:, :, None]
            # subtle warm/cool leaf variance
            img[n_base > 0.28] *= 1.12
            img[n_base < -0.32] *= 0.82
        elif kind == 'moss':
            tuft = fbm(n, [8, 16, 32, 64], rng)
            height = tuft
            bump_str = 3.8
            img *= np.clip(0.85 + 0.38 * tuft, 0.35, 1.32)[:, :, None]
        elif kind == 'rock':
            crag = fbm(n, [4, 8, 16, 32, 64], rng)
            crack = 1.0 - np.abs(fbm(n, [4, 8, 16], rng))
            speck = (n_fine > 0.48).astype(np.float32) * 0.12 - (n_fine < -0.48).astype(np.float32) * 0.12
            height = crag * 0.58 - (crack ** 5) * 0.55
            bump_str = 3.4
            img *= np.clip(0.92 + 0.20 * crag + speck - (crack ** 6) * 0.20, 0.42, 1.24)[:, :, None]
            lichen = (n_base > 0.44) & (n_fine > 0.22)
            img[lichen] = img[lichen] * 0.68 + np.array(hex_lin('6c7557')) * 0.32
        elif kind == 'strata':
            band = fbm(n, [6, 12, 24, 48], rng, stretch_x=0.38, stretch_y=2.8)
            height = band * 0.75 + n_fine * 0.25
            bump_str = 4.8
            img *= np.clip(0.86 + 0.38 * band + 0.12 * n_fine, 0.26, 1.28)[:, :, None]
        elif kind == 'reef':
            pores = np.clip((n_base + n_fine * 0.55), -1, 1)
            height = pores
            bump_str = 5.0
            img *= np.clip(0.85 + 0.36 * pores, 0.22, 1.25)[:, :, None]
            algae = (n_base > 0.22) & (y < 0.62)
            img[algae] = img[algae] * 0.52 + np.array(hex_lin('3b5c30')) * 0.48
        elif kind == 'sand':
            rip = np.sin(y * 18.0 * pi + n_base * 1.9) * 0.32 + n_fine * 0.22
            height = rip
            bump_str = 2.0
            img *= np.clip(0.94 + 0.13 * rip, 0.65, 1.15)[:, :, None]
        elif kind == 'soil':
            height = n_base * 0.6 + n_fine * 0.4
            bump_str = 3.4
            img *= np.clip(0.85 + 0.34 * height, 0.28, 1.25)[:, :, None]
        elif kind == 'cap':
            height = n_fine * 0.20 + n_base * 0.14
            bump_str = 1.0
            img *= np.clip(0.92 + 0.16 * n_base, 0.56, 1.16)[:, :, None]
        elif kind == 'metal':
            height = n_base * 0.3 + n_fine * 0.25
            bump_str = 1.8
            img *= np.clip(0.92 + 0.18 * n_base, 0.4, 1.2)[:, :, None]
            rust = (n_base > 0.32)
            img[rust] = np.array(hex_lin('754328'))

        col_im = pack_image(key + '_finish', np.clip(img, 0.0, 1.0) ** (1.0 / 2.2), 'sRGB')
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = col_im
        tex.location = (-480, 220)
        nt.links.new(tex.outputs['Color'], bs['Base Color'])

        if bump_str > 0 and level_has_normals:
            nmap_im = pack_image(key + '_normal', height_to_normal(height, bump_str), 'Non-Color')
            ntex = nt.nodes.new('ShaderNodeTexImage')
            ntex.image = nmap_im
            ntex.location = (-480, -100)
            nmap = nt.nodes.new('ShaderNodeNormalMap')
            nmap.location = (-190, -100)
            nmap.inputs['Strength'].default_value = 0.85
            nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
            nt.links.new(nmap.outputs['Normal'], bs['Normal'])

    mats[key] = m
    return m


level_has_normals = True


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
    obj.empty_display_size = 0.08
    return obj


def group(tag, pos=(0, 0, 0)):
    global root
    root = None
    root = pivot(tag, pos)
    root['module'] = tag
    return root


def proxy(x, y, z, w, d, h):
    hull.append((x, y, z, max(w, 0.05), max(d, 0.05), max(h, 0.05)))


def make_mesh(name, verts, faces, mat_key, smooth=True):
    data = B.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    if smooth:
        for p in data.polygons:
            p.use_smooth = True
    o = link(name, data)
    o.data.materials.append(material(mat_key))
    return o


def tube(mat_key, pts, radii, segs=None, cap_start=True, cap_end=True, flare=0.0, twist=0.0, lobes=5):
    segs = segs or [12, 7, 5][level]
    rings = []
    verts = []
    faces = []
    n_pts = len(pts)
    prev_up = Vector((1, 0, 0))
    for i, (p, r) in enumerate(zip(pts, radii)):
        pv = Vector(p)
        t_len = i / max(1, n_pts - 1)
        if i == 0:
            tangent = (Vector(pts[1]) - pv).normalized()
        elif i == n_pts - 1:
            tangent = (pv - Vector(pts[-2])).normalized()
        else:
            tangent = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        if tangent.length < 1e-6:
            tangent = Vector((0, 0, 1))
        up = prev_up - tangent * prev_up.dot(tangent)
        if up.length < 1e-4:
            alt = Vector((0, 1, 0)) if abs(tangent.y) < 0.85 else Vector((1, 0, 0))
            up = alt - tangent * alt.dot(tangent)
        up.normalize()
        prev_up = up
        side = tangent.cross(up).normalized()
        ang0 = twist * t_len
        fl_w = flare * max(0.0, 1.0 - t_len * 3.2) ** 2
        ring = []
        for s in range(segs):
            a = ang0 + 2 * pi * s / segs
            rr = r * (1.0 + fl_w * (0.55 + 0.45 * cos(lobes * a)))
            offset = (up * cos(a) + side * sin(a)) * rr
            ring.append(len(verts))
            verts.append(tuple(pv + offset))
        rings.append(ring)
    for i in range(n_pts - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            faces.append((r0[s], r0[ns], r1[ns], r1[s]))
    if cap_start and radii[0] > 0.002:
        faces.append(tuple(reversed(rings[0])))
    if cap_end and radii[-1] > 0.002:
        faces.append(tuple(rings[-1]))
    return make_mesh(mat_key, verts, faces, mat_key, smooth=(segs >= 6))


def leaf_card_cluster(mat_key, center, rx, ry, rz, count, seed, hi_mat=None, card_size=0.38):
    """Build lush real-time game foliage using crossed curved leaf sprigs."""
    rng = np.random.default_rng(seed)
    cnt = max(6, int(round(count * 1.45 * [1.0, 0.42, 0.18][level])))
    scale_mul = [1.08, 1.48, 2.05][level]
    verts_by_mat = {mat_key: ([], [])}
    if hi_mat and hi_mat != mat_key:
        verts_by_mat[hi_mat] = ([], [])

    for j in range(cnt):
        theta = rng.uniform(0, 2 * pi)
        phi = math.acos(rng.uniform(-0.82, 1.0))
        rad = rng.uniform(0.08, 0.96) ** 0.65
        ox = center[0] + sin(phi) * cos(theta) * rx * rad
        oy = center[1] + sin(phi) * sin(theta) * ry * rad
        oz = center[2] + cos(phi) * rz * rad
        mk = hi_mat if (hi_mat and hi_mat != mat_key and (cos(phi) > 0.0 or rng.random() > 0.58)) else mat_key
        vs, fs = verts_by_mat[mk]

        base_rot = Matrix.Rotation(rng.uniform(0, 2 * pi), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.95, 0.95), 3, 'X') @ Matrix.Rotation(rng.uniform(-0.7, 0.7), 3, 'Y')
        sz = card_size * scale_mul * rng.uniform(0.78, 1.32)
        wd = sz * rng.uniform(0.68, 0.92)
        fold = sz * rng.uniform(0.10, 0.22)
        origin = Vector((ox, oy, oz))
        # Rounded 6-vertex ovate leaf pair (much softer silhouette than sharp kites)
        for sub_yaw in ((0.0, 1.05) if level == 0 else (0.0,)):
            rot = base_rot @ Matrix.Rotation(sub_yaw, 3, 'Z')
            local_pts = [
                Vector((0.0, -sz * 0.52, 0.0)),
                Vector((-wd * 0.48, -sz * 0.18, fold * 0.7)),
                Vector((-wd * 0.42, sz * 0.28, fold)),
                Vector((0.0, sz * 0.60, fold * 0.25)),
                Vector((wd * 0.42, sz * 0.28, fold)),
                Vector((wd * 0.48, -sz * 0.18, fold * 0.7)),
                Vector((0.0, sz * 0.04, -fold * 0.28)),
            ]
            idx0 = len(vs)
            for lp in local_pts:
                vs.append(tuple(origin + rot @ lp))
            for k in range(6):
                fs.append((idx0 + 6, idx0 + k, idx0 + ((k + 1) % 6)))

    for mk, (vs, fs) in verts_by_mat.items():
        if vs:
            make_mesh(mk, vs, fs, mk, smooth=True)


def rock_mesh(mat_key, center, scale, subdiv=None, rough=0.28, cuts=9, flat_bottom=True, strata=0.0, seed=0, smooth=True):
    """Sculpt angular realistic rock via geological cleavage planes + ridged fBm displacement."""
    subdiv = subdiv if subdiv is not None else [3, 2, 1][level]
    if level == 2 and subdiv > 1:
        subdiv = 1
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    cx, cy, cz = center
    sx, sy, sz = scale
    rng = np.random.default_rng(seed)

    # Random cleavage plane normals & distances
    planes = []
    for _ in range(cuts):
        v = rng.normal(0, 1, 3)
        v /= (np.linalg.norm(v) + 1e-6)
        dist = rng.uniform(0.62, 0.90)
        planes.append((Vector(v), dist))

    # Deterministic 3D wave vectors for organic ridge perturbation
    waves = [(Vector(rng.normal(0, 1, 3)).normalized() * rng.uniform(1.8, 5.2), rng.uniform(0, 6.28)) for _ in range(6)]

    for vert in bm.verts:
        p = vert.co.copy()
        # Apply planar chipping (authentic fractured rock faces)
        for nrm, dist in planes:
            d = p.dot(nrm)
            if d > dist:
                p -= nrm * (d - dist) * 0.72
        # Add multi-direction ridged noise
        ridge = 0.0
        for wv, ph in waves:
            ridge += (1.0 - abs(sin(p.dot(wv) + ph))) * 0.16
        disp = 1.0 + rough * (ridge - 0.45)
        if strata > 0:
            disp += strata * sin(p.z * 11.5 + seed) * (0.6 + 0.4 * cos(p.x * 3.2))
        px, py, pz = p.x * sx * disp, p.y * sy * disp, p.z * sz * disp
        if flat_bottom and pz < -sz * 0.36:
            pz = -sz * 0.36 + (pz + sz * 0.36) * 0.18
        vert.co = Vector((cx + px, cy + py, cz + pz))

    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    for poly in data.polygons:
        poly.use_smooth = smooth
    o = link(mat_key, data)
    o.data.materials.append(material(mat_key))
    return o


def blob(mat_key, center, scale, subdiv=None, rough=0.22, flat_bottom=False, strata=0.0, seed=0):
    return rock_mesh(mat_key, center, scale, subdiv=subdiv, rough=rough, cuts=4 if rough > 0.2 else 0,
                     flat_bottom=flat_bottom, strata=strata, seed=seed, smooth=(rough < 0.22))


def blade(mat_key, base_pos, yaw, height, width, arch, segs=None, twist=0.0):
    segs = segs or [6, 3, 2][level]
    bx, by, bz = base_pos
    dx, dy = cos(yaw), sin(yaw)
    verts = []
    faces = []
    for i in range(segs + 1):
        t = i / segs
        w = width * (1.0 - 0.94 * (t ** 1.35))
        reach = arch * (t ** 1.65)
        zh = height * (t - 0.18 * (t ** 2.3))
        cx = bx + dx * reach
        cy = by + dy * reach
        cz = bz + zh
        ang = yaw + pi * 0.5 + twist * t
        sx, sy = cos(ang), sin(ang)
        if i == segs:
            verts.append((cx, cy, cz))
        else:
            verts.append((cx - sx * w, cy - sy * w, cz))
            verts.append((cx + sx * w, cy + sy * w, cz))
    for i in range(segs - 1):
        a = i * 2
        faces.append((a, a + 1, a + 3, a + 2))
    last = (segs - 1) * 2
    faces.append((last, last + 1, last + 2))
    return make_mesh(mat_key, verts, faces, mat_key, smooth=True)


def box_mesh(mat_key, cx, cy, cz, w, d, h, yaw=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * h))
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    o = link(mat_key, data)
    o.location = (cx, cy, cz)
    o.rotation_euler = (0, 0, yaw)
    o.data.materials.append(material(mat_key))
    return o


def disc(mat_key, cx, cy, cz, r, h, segs=None, top_r=None):
    segs = segs or [20, 12, 8][level]
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if top_r is None else top_r, depth=h)
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:
        p.use_smooth = (len(p.vertices) == 4 and segs >= 10)
    o = link(mat_key, data)
    o.location = (cx, cy, cz)
    o.data.materials.append(material(mat_key))
    return o


def lathe_mushroom_cap(cap_mat, gill_mat, center, radius, height, segs=None, spots=False, seed=0):
    """Organic smooth dome mushroom cap with underside gills and optional 3D spots."""
    segs = segs or [22, 12, 7][level]
    cx, cy, cz = center
    profile = [(0.0, height), (0.36, height * 0.93), (0.68, height * 0.72), (0.90, height * 0.42), (1.0, height * 0.14), (0.96, 0.0)]
    verts = [(cx, cy, cz + height)]
    rings = []
    for pr, pz in profile[1:]:
        ring = []
        for s in range(segs):
            a = 2 * pi * s / segs
            wob = 1.0 + 0.03 * sin(a * 3.0 + cx * 7.0)
            ring.append(len(verts))
            verts.append((cx + cos(a) * radius * pr * wob, cy + sin(a) * radius * pr * wob, cz + pz))
        rings.append(ring)
    faces = []
    for s in range(segs):
        ns = (s + 1) % segs
        faces.append((0, rings[0][ns], rings[0][s]))
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            faces.append((r0[s], r0[ns], r1[ns], r1[s]))
    make_mesh(cap_mat, verts, faces, cap_mat, smooth=True)
    # Underside gill disc
    g_verts = [(cx, cy, cz)]
    g_ring = []
    for s in range(segs):
        a = 2 * pi * s / segs
        g_ring.append(len(g_verts))
        g_verts.append((cx + cos(a) * radius * 0.95, cy + sin(a) * radius * 0.95, cz))
    g_faces = [(0, g_ring[s], g_ring[(s + 1) % segs]) for s in range(segs)]
    make_mesh(gill_mat, g_verts, g_faces, gill_mat, smooth=False)
    if spots and level < 2:
        rng = np.random.default_rng(seed)
        n_sp = 10 if level == 0 else 5
        for k in range(n_sp):
            a = rng.uniform(0, 2 * pi)
            t = rng.uniform(0.18, 0.78)
            sr = radius * rng.uniform(0.08, 0.14)
            px = cx + cos(a) * radius * t
            py = cy + sin(a) * radius * t
            pz = cz + height * (1.0 - (t ** 1.9)) * 0.96 + sr * 0.12
            blob('flower_white', (px, py, pz), (sr, sr, sr * 0.35), subdiv=0, rough=0.05, seed=seed + k)


def flower(stem_mat, petal_mat, center_mat, pos, height, radius, yaw, seed):
    rng = np.random.default_rng(seed)
    bx, by, bz = pos
    tx = bx + cos(yaw) * height * 0.16
    ty = by + sin(yaw) * height * 0.16
    tz = bz + height
    tube(stem_mat, [(bx, by, bz), ((bx + tx) * 0.5, (by + ty) * 0.5, bz + height * 0.52), (tx, ty, tz)],
         [0.010, 0.008, 0.006], segs=max(4, [6, 4, 4][level]))
    petals = [6, 5, 4][level]
    vs, fs = [], []
    for p in range(petals):
        a = yaw + 2 * pi * p / petals
        dx, dy = cos(a), sin(a)
        sx, sy = -dy, dx
        idx0 = len(vs)
        vs.append((tx, ty, tz))
        vs.append((tx + dx * radius * 0.55 - sx * radius * 0.34, ty + dy * radius * 0.55 - sy * radius * 0.34, tz + radius * 0.14))
        vs.append((tx + dx * radius * 1.05, ty + dy * radius * 1.05, tz + rng.uniform(0.0, 0.018)))
        vs.append((tx + dx * radius * 0.55 + sx * radius * 0.34, ty + dy * radius * 0.55 + sy * radius * 0.34, tz + radius * 0.14))
        fs.append((idx0, idx0 + 3, idx0 + 2, idx0 + 1))
    make_mesh(petal_mat, vs, fs, petal_mat, smooth=True)
    blob(center_mat, (tx, ty, tz + 0.012), (radius * 0.28, radius * 0.28, radius * 0.18), subdiv=0, rough=0.06, seed=seed + 99)


def build_oak(young=False):
    rng = np.random.default_rng((201 if young else 101) + seed_arg * 13)
    sc = (0.58 if young else 1.0) * age_scale
    h = (5.0 if young else 7.6) * sc
    base_r = (0.19 if young else 0.42) * sc
    group('Trunk', (0, 0, 0))
    pts = [
        (0, 0, 0),
        (0.06 * sc, -0.04 * sc, h * 0.18),
        (0.09 * sc, -0.02 * sc, h * 0.36),
        (-0.04 * sc, 0.07 * sc, h * 0.54),
        (0.02 * sc, 0.02 * sc, h * 0.68),
    ]
    radii = [base_r * 1.28, base_r * 0.90, base_r * 0.72, base_r * 0.56, base_r * 0.32]
    tube('oak_bark', pts, radii, segs=[16, 9, 5][level], flare=(0.45 if not young else 0.28), lobes=5, twist=0.25)

    n_br = 6 if not young else 4
    tips = []
    for i in range(n_br):
        a = 2 * pi * i / n_br + rng.uniform(-0.24, 0.24)
        start_z = h * rng.uniform(0.36, 0.56)
        reach = (1.85 if young else 3.15) * sc * rng.uniform(0.78, 1.15)
        end_z = start_z + (1.35 if young else 2.25) * sc * rng.uniform(0.75, 1.15)
        p0 = (cos(a) * base_r * 0.22, sin(a) * base_r * 0.22, start_z)
        mid = (cos(a) * reach * 0.52, sin(a) * reach * 0.52, (start_z + end_z) * 0.54)
        end = (cos(a) * reach, sin(a) * reach, end_z)
        tube('oak_bark', [p0, mid, end], [base_r * 0.38, base_r * 0.21, base_r * 0.075], segs=[8, 5, 4][level])
        tips.append(end)
        # Secondary fork twigs
        if level < 2:
            for side in (-1, 1):
                sa = a + side * rng.uniform(0.42, 0.78)
                slen = reach * rng.uniform(0.38, 0.55)
                sub_end = (mid[0] + cos(sa) * slen, mid[1] + sin(sa) * slen, mid[2] + rng.uniform(0.45, 0.95) * sc)
                tube('oak_bark', [mid, sub_end], [base_r * 0.16, base_r * 0.055], segs=[6, 4, 4][level])
                tips.append(sub_end)
    proxy(0, 0, h * 0.34, base_r * 2.1, base_r * 2.1, h * 0.68)

    group('Canopy', (0, 0, h * 0.68))
    leaf_main = 'young_leaf' if young else 'oak_leaf'
    leaf_hi = 'young_leaf' if young else 'oak_leaf_hi'
    for i, t in enumerate(tips):
        leaf_card_cluster(leaf_main, t, 1.18 * sc, 1.18 * sc, 0.88 * sc, 24 if young else 34,
                          300 + i * 29 + seed_arg, hi_mat=leaf_hi, card_size=0.40 * sc)
    leaf_card_cluster(leaf_hi, (0, 0, h * 0.82), 1.95 * sc, 1.85 * sc, 1.25 * sc, 48 if young else 72,
                      444 + seed_arg, hi_mat=leaf_hi, card_size=0.44 * sc)
    proxy(0, 0, h * 0.72, 4.1 * sc, 4.1 * sc, 2.9 * sc)


def build_pine():
    rng = np.random.default_rng(303 + seed_arg * 17)
    sc = age_scale
    h = 10.6 * sc
    base_r = 0.34 * sc
    group('Trunk', (0, 0, 0))
    pts = [(0, 0, 0), (0.04 * sc, -0.02 * sc, h * 0.28), (-0.03 * sc, 0.03 * sc, h * 0.64), (0, 0, h * 0.96)]
    radii = [base_r * 1.2, base_r * 0.80, base_r * 0.42, 0.05 * sc]
    tube('pine_bark', pts, radii, segs=[14, 8, 5][level], flare=0.35, lobes=5)
    proxy(0, 0, h * 0.48, base_r * 2.0, base_r * 2.0, h * 0.96)

    group('Needles', (0, 0, h * 0.50))
    tiers = [10, 7, 5][level]
    for i in range(tiers):
        t = i / max(1, tiers - 1)
        z = h * (0.22 + t * 0.74)
        rad = (2.75 * (1.0 - t * 0.78) + 0.22) * sc
        n_b = max(4, int(round((9 - t * 3) * [1.0, 0.75, 0.6][level])))
        for b in range(n_b):
            a = 2 * pi * b / n_b + i * 0.72 + rng.uniform(-0.18, 0.18)
            dx, dy = cos(a), sin(a)
            end = (dx * rad, dy * rad, z - 0.38 * (1.0 - t) * sc)
            if level < 2:
                tube('pine_bark', [(0, 0, z), (dx * rad * 0.5, dy * rad * 0.5, z - 0.12 * sc), end],
                     [0.055 * (1 - t * 0.5) * sc, 0.035 * sc, 0.015 * sc], segs=4)
            leaf_card_cluster('pine_needle', (dx * rad * 0.62, dy * rad * 0.62, z - 0.16 * (1 - t) * sc),
                              rad * 0.55, rad * 0.46, (0.34 + 0.12 * (1 - t)) * sc,
                              18 if level == 0 else 10, 500 + i * 41 + b, hi_mat='pine_needle_hi', card_size=0.38 * sc)
    leaf_card_cluster('pine_needle_hi', (0, 0, h * 0.97), 0.36 * sc, 0.36 * sc, 0.72 * sc, 24, 911, card_size=0.30 * sc)
    proxy(0, 0, h * 0.58, 3.6 * sc, 3.6 * sc, h * 0.68)


def build_birch():
    sc = age_scale
    h = 8.4 * sc
    group('Trunk', (0, 0, 0))
    tips = []
    for k, (ox, oy, tilt_x, tilt_y, hr, r0) in enumerate([(0.0, 0.0, 0.22, -0.08, 1.0, 0.18), (-0.18, 0.14, -0.52, 0.34, 0.84, 0.13)]):
        if level == 2 and k == 1:
            continue
        pts = [(ox * sc, oy * sc, 0),
               ((ox + tilt_x * 0.32) * sc, (oy + tilt_y * 0.32) * sc, h * hr * 0.34),
               ((ox + tilt_x * 0.74) * sc, (oy + tilt_y * 0.74) * sc, h * hr * 0.70),
               ((ox + tilt_x) * sc, (oy + tilt_y) * sc, h * hr * 0.92)]
        tube('birch_bark', pts, [r0 * 1.15 * sc, r0 * 0.80 * sc, r0 * 0.48 * sc, r0 * 0.18 * sc],
             segs=[12, 7, 5][level], flare=0.28, lobes=4)
        tips.append(pts[-1])
        tips.append(((pts[2][0] + pts[3][0]) * 0.5 + 0.85 * sc * (1 if k == 0 else -1), pts[2][1] + 0.42 * sc, h * hr * 0.76))
        if level < 2:
            tube('birch_bark', [pts[2], tips[-1]], [r0 * 0.32 * sc, 0.025 * sc], segs=5)
    proxy(0, 0, h * 0.44, 0.68 * sc, 0.68 * sc, h * 0.88)

    group('Canopy', (0, 0, h * 0.74))
    for i, t in enumerate(tips):
        leaf_card_cluster('birch_leaf', t, 1.38 * sc, 1.28 * sc, 1.22 * sc, 56, 610 + i * 33 + seed_arg, hi_mat='young_leaf', card_size=0.34 * sc)
    proxy(0, 0, h * 0.74, 2.8 * sc, 2.8 * sc, 3.0 * sc)


def build_maple():
    rng = np.random.default_rng(505 + seed_arg * 23)
    sc = age_scale
    h = 6.9 * sc
    base_r = 0.32 * sc
    group('Trunk', (0, 0, 0))
    pts = [(0, 0, 0), (0.06 * sc, 0.05 * sc, h * 0.25), (-0.05 * sc, -0.04 * sc, h * 0.52)]
    tube('oak_bark', pts, [base_r * 1.25, base_r * 0.86, base_r * 0.52], segs=[14, 8, 5][level], flare=0.40, lobes=5)
    tips = []
    for i in range(6):
        a = 2 * pi * i / 6 + rng.uniform(-0.22, 0.22)
        end = (cos(a) * 2.55 * sc, sin(a) * 2.55 * sc, h * rng.uniform(0.62, 0.82))
        mid = (end[0] * 0.52, end[1] * 0.52, (h * 0.42 + end[2]) * 0.54)
        tube('oak_bark', [(0, 0, h * 0.42), mid, end], [base_r * 0.38, base_r * 0.20, base_r * 0.075], segs=[8, 5, 4][level])
        tips.append(end)
    proxy(0, 0, h * 0.3, base_r * 2.0, base_r * 2.0, h * 0.6)

    group('Canopy', (0, 0, h * 0.66))
    palette = ['maple_red', 'maple_orange', 'maple_gold']
    for i, t in enumerate(tips):
        leaf_card_cluster(palette[i % 3], t, 1.32 * sc, 1.32 * sc, 0.92 * sc, 48, 720 + i * 19 + seed_arg, hi_mat=palette[(i + 1) % 3], card_size=0.38 * sc)
    leaf_card_cluster('maple_red', (0, 0, h * 0.82), 1.85 * sc, 1.75 * sc, 1.18 * sc, 64, 811 + seed_arg, hi_mat='maple_gold', card_size=0.42 * sc)
    proxy(0, 0, h * 0.72, 3.9 * sc, 3.9 * sc, 2.7 * sc)


def build_dead_tree():
    rng = np.random.default_rng(606 + seed_arg * 29)
    sc = age_scale
    h = 6.2 * sc
    group('Trunk', (0, 0, 0))
    pts = [(0, 0, 0), (0.14 * sc, -0.05 * sc, h * 0.28), (-0.10 * sc, 0.16 * sc, h * 0.58), (0.28 * sc, 0.22 * sc, h * 0.92)]
    tube('dead_bark', pts, [0.32 * sc, 0.24 * sc, 0.16 * sc, 0.05 * sc], segs=[12, 7, 5][level], flare=0.42, lobes=5, twist=0.4)
    proxy(0, 0, h * 0.45, 0.65 * sc, 0.65 * sc, h * 0.9)

    group('Branches', (0, 0, h * 0.52))
    for i in range(6 if level < 2 else 3):
        z0 = h * (0.34 + 0.08 * i)
        a = i * 1.15 + rng.uniform(-0.2, 0.2)
        ln = (1.1 + rng.random() * 1.2) * sc
        p0 = (0.04 * sc, 0.02 * sc, z0)
        p1 = (cos(a) * ln * 0.55, sin(a) * ln * 0.55, z0 + ln * 0.35)
        p2 = (cos(a) * ln, sin(a) * ln, z0 + ln * 0.62)
        tube('dead_bark', [p0, p1, p2], [0.10 * sc, 0.062 * sc, 0.02 * sc], segs=[6, 4, 4][level])
        if level == 0:
            a2 = a + 0.65
            tube('dead_bark', [p1, (p1[0] + cos(a2) * 0.55 * sc, p1[1] + sin(a2) * 0.55 * sc, p1[2] + 0.45 * sc)],
                 [0.045 * sc, 0.015 * sc], segs=5)


def build_street_tree():
    sc = age_scale
    group('Grate', (0, 0, 0))
    box_mesh('soil', 0, 0, 0.025, 1.56, 1.56, 0.05)
    for k in (-0.76, 0.76):
        box_mesh('concrete', k, 0, 0.055, 0.14, 1.66, 0.11)
        box_mesh('concrete', 0, k, 0.055, 1.66, 0.14, 0.11)
    if level < 2:
        for i in range(-3, 4):
            if abs(i) < 1:
                continue
            box_mesh('grate', i * 0.2, 0, 0.068, 0.04, 1.38, 0.024)
            box_mesh('grate', 0, i * 0.2, 0.068, 1.38, 0.04, 0.024)
    proxy(0, 0, 0.06, 1.68, 1.68, 0.12)

    group('Trunk', (0, 0, 0.05))
    h = 5.4 * sc
    tube('oak_bark', [(0, 0, 0.05), (0.04, -0.02, h * 0.35), (0, 0, h * 0.56)], [0.21 * sc, 0.16 * sc, 0.11 * sc], segs=[12, 7, 5][level], flare=0.22)
    if level == 0:
        for sx in (-0.36, 0.36):
            tube('cut_wood', [(sx, 0, 0.05), (sx, 0, 1.35)], [0.032, 0.028], segs=6)
        box_mesh('grate', 0, 0, 1.15, 0.76, 0.06, 0.04)
    proxy(0, 0, h * 0.28, 0.44 * sc, 0.44 * sc, h * 0.56)

    group('Canopy', (0, 0, h * 0.72))
    leaf_card_cluster('oak_leaf', (0, 0, h * 0.72), 1.85 * sc, 1.85 * sc, 1.42 * sc, 120, 907 + seed_arg, hi_mat='oak_leaf_hi', card_size=0.40 * sc)
    proxy(0, 0, h * 0.72, 3.0 * sc, 3.0 * sc, 2.3 * sc)


def build_sakura():
    rng = np.random.default_rng(808 + seed_arg * 11)
    sc = age_scale
    h = 6.2 * sc
    group('Trunk', (0, 0, 0))
    pts = [(0, 0, 0), (0.24 * sc, -0.06 * sc, h * 0.20), (0.48 * sc, 0.04 * sc, h * 0.38), (0.58 * sc, 0.08 * sc, h * 0.52)]
    tube('sakura_bark', pts, [0.34 * sc, 0.26 * sc, 0.20 * sc, 0.14 * sc], segs=[14, 8, 5][level], flare=0.44, lobes=5, twist=0.35)
    tips = []
    for i in range(6):
        a = 2 * pi * i / 6 + rng.uniform(-0.22, 0.22)
        p0 = pts[-1]
        end = (p0[0] + cos(a) * 2.25 * sc, p0[1] + sin(a) * 2.25 * sc, h * rng.uniform(0.62, 0.78))
        mid = ((p0[0] + end[0]) * 0.5, (p0[1] + end[1]) * 0.5, (p0[2] + end[2]) * 0.54)
        tube('sakura_bark', [p0, mid, end], [0.13 * sc, 0.08 * sc, 0.032 * sc], segs=[8, 5, 4][level])
        tips.append(end)
        if level < 2:
            sa = a + (0.55 if i % 2 == 0 else -0.55)
            sub_end = (mid[0] + cos(sa) * 1.15 * sc, mid[1] + sin(sa) * 1.15 * sc, mid[2] + 0.55 * sc)
            tube('sakura_bark', [mid, sub_end], [0.06 * sc, 0.024 * sc], segs=5)
            tips.append(sub_end)
    proxy(0.25 * sc, 0, h * 0.28, 0.72 * sc, 0.72 * sc, h * 0.56)

    group('Blossoms', (0.3 * sc, 0, h * 0.68))
    for i, t in enumerate(tips):
        leaf_card_cluster('sakura', t, 1.18 * sc, 1.18 * sc, 0.72 * sc, 36, 1020 + i * 17 + seed_arg, hi_mat='sakura_deep', card_size=0.34 * sc)
    leaf_card_cluster('sakura', (0.42 * sc, 0, h * 0.80), 1.85 * sc, 1.78 * sc, 0.96 * sc, 64, 1111 + seed_arg, hi_mat='sakura_deep', card_size=0.38 * sc)
    proxy(0.35 * sc, 0, h * 0.70, 3.8 * sc, 3.8 * sc, 2.2 * sc)


def build_planter_tree():
    sc = age_scale
    group('Planter', (0, 0, 0))
    box_mesh('concrete', 0, 0, 0.34, 1.32, 1.32, 0.68)
    box_mesh('concrete', 0, 0, 0.70, 1.42, 1.42, 0.09)
    box_mesh('soil', 0, 0, 0.68, 1.18, 1.18, 0.08)
    proxy(0, 0, 0.37, 1.42, 1.42, 0.74)

    group('Trunk', (0, 0, 0.68))
    tube('oak_bark', [(0, 0, 0.66), (0.02, 0, 1.25), (0, 0, 1.88)], [0.095, 0.075, 0.055], segs=[10, 6, 5][level])
    group('Canopy', (0, 0, 2.25))
    leaf_card_cluster('hedge_leaf', (0, 0, 2.25), 0.76 * sc, 0.76 * sc, 0.72 * sc, 72, 1201 + seed_arg, hi_mat='oak_leaf_hi', card_size=0.28 * sc)
    proxy(0, 0, 2.25, 1.35 * sc, 1.35 * sc, 1.25 * sc)


def build_hedge():
    group('Base', (0, 0, 0))
    for x in (-0.9, -0.3, 0.3, 0.9):
        tube('oak_bark', [(x, 0, 0), (x, 0, 0.44)], [0.055, 0.032], segs=[6, 4, 4][level])
    proxy(0, 0, 0.6, 2.8, 0.86, 1.2)

    group('Foliage', (0, 0, 0.62))
    box_mesh('hedge_leaf', 0, 0, 0.60, 2.58, 0.64, 0.92)
    leaf_card_cluster('hedge_leaf', (0, 0, 0.62), 1.42, 0.44, 0.58, 120, 1320 + seed_arg, hi_mat='oak_leaf_hi', card_size=0.28)


def build_bush():
    sc = age_scale
    group('Stems', (0, 0, 0))
    for i in range(5 if level < 2 else 2):
        a = 2 * pi * i / 5
        tube('oak_bark', [(0, 0, 0), (cos(a) * 0.28 * sc, sin(a) * 0.28 * sc, 0.46 * sc)], [0.042, 0.02], segs=5)
    proxy(0, 0, 0.48 * sc, 1.3 * sc, 1.2 * sc, 0.96 * sc)

    group('Foliage', (0, 0, 0.52 * sc))
    leaf_card_cluster('bush_leaf', (0, 0, 0.52 * sc), 0.90 * sc, 0.84 * sc, 0.60 * sc, 96, 1420 + seed_arg, hi_mat='young_leaf', card_size=0.30 * sc)


def build_flower_bed():
    rng = np.random.default_rng(1501 + seed_arg)
    group('Border', (0, 0, 0))
    box_mesh('soil', 0, 0, 0.11, 2.24, 1.16, 0.22)
    for k in (-1.18, 1.18):
        box_mesh('granite', k, 0, 0.13, 0.14, 1.34, 0.26)
    for k in (-0.61, 0.61):
        box_mesh('granite', 0, k, 0.13, 2.24, 0.14, 0.26)
    proxy(0, 0, 0.13, 2.5, 1.36, 0.26)

    group('Plants', (0, 0, 0.22))
    cnt = [26, 12, 5][level]
    cols = ['flower_yellow', 'flower_white', 'flower_violet', 'flower_red']
    for i in range(cnt):
        px = rng.uniform(-0.98, 0.98)
        py = rng.uniform(-0.46, 0.46)
        flower('grass', cols[i % len(cols)], 'flower_yellow' if i % 4 else 'oak_bark',
               (px, py, 0.21), rng.uniform(0.26, 0.50), rng.uniform(0.055, 0.095), rng.uniform(0, 2 * pi), 1530 + i)
        if level < 2:
            blade('grass', (px, py, 0.20), rng.uniform(0, 2 * pi), rng.uniform(0.18, 0.36), 0.028, 0.14)


def build_palm():
    rng = np.random.default_rng(1601 + seed_arg)
    sc = age_scale
    h = 8.8 * sc
    group('Trunk', (0, 0, 0))
    pts = []
    radii = []
    n_seg = [18, 9, 6][level]
    for i in range(n_seg + 1):
        t = i / n_seg
        x = sin(t * pi * 0.68) * 1.12 * sc
        y = -0.22 * t * t * sc
        z = h * t
        r = (0.31 * (1.0 - 0.54 * t) + 0.02 * (1 if i % 2 == 0 else -1) * (1.0 if level == 0 else 0.0)) * sc
        pts.append((x, y, z))
        radii.append(max(0.11 * sc, r))
    tube('palm_bark', pts, radii, segs=[14, 8, 5][level], flare=0.38, lobes=6)
    top = pts[-1]
    proxy(top[0] * 0.45, top[1] * 0.45, h * 0.46, 0.65 * sc, 0.65 * sc, h * 0.92)

    group('Fronds', top)
    n_f = [14, 9, 6][level]
    leaf_vs, leaf_fs = [], []
    leaf_hi_vs, leaf_hi_fs = [], []
    for i in range(n_f):
        a = 2 * pi * i / n_f + rng.uniform(-0.14, 0.14)
        fl = rng.uniform(2.6, 3.35) * sc
        pitch = rng.uniform(-0.12, 0.56) if i >= 5 else rng.uniform(0.32, 0.72)
        dx, dy = cos(a), sin(a)
        side_x, side_y = -dy, dx
        segs = [16, 8, 4][level]
        f_pts = []
        for s in range(segs + 1):
            u = s / segs
            rr = fl * u
            zz = top[2] + rr * sin(pitch) - (u ** 1.85) * 1.85 * sc
            f_pts.append((top[0] + dx * rr, top[1] + dy * rr, zz))
        tube('palm_leaf', f_pts, [0.048 * sc * (1 - 0.78 * (s / segs)) for s in range(segs + 1)], segs=max(4, [5, 4, 4][level]))
        # Dense overlapping drooping leaflets per side!
        target_vs, target_fs = (leaf_hi_vs, leaf_hi_fs) if i < 5 else (leaf_vs, leaf_fs)
        for s in range(1, segs + 1):
            u = s / segs
            p = f_pts[s]
            lf_len = (0.76 * sin(u * pi) + 0.16) * sc
            lf_w = 0.095 * sc * (1.0 if level == 0 else 1.45 if level == 1 else 2.2)
            for side in (-1, 1):
                mid = (p[0] + side_x * side * lf_len * 0.58 + dx * lf_w * 0.6,
                       p[1] + side_y * side * lf_len * 0.58 + dy * lf_w * 0.6,
                       p[2] - 0.08 * sc)
                tip = (p[0] + side_x * side * lf_len + dx * lf_w * 1.25,
                       p[1] + side_y * side * lf_len + dy * lf_w * 1.25,
                       p[2] - 0.34 * sc)
                idx0 = len(target_vs)
                target_vs.append((p[0] - dx * lf_w * 0.65, p[1] - dy * lf_w * 0.65, p[2]))
                target_vs.append((p[0] + dx * lf_w * 0.65, p[1] + dy * lf_w * 0.65, p[2]))
                target_vs.append((mid[0] + dx * lf_w * 0.35, mid[1] + dy * lf_w * 0.35, mid[2]))
                target_vs.append(tip)
                target_vs.append((mid[0] - dx * lf_w * 0.35, mid[1] - dy * lf_w * 0.35, mid[2]))
                target_fs.append((idx0, idx0 + 1, idx0 + 2, idx0 + 4))
                target_fs.append((idx0 + 4, idx0 + 2, idx0 + 3))
    if leaf_vs:
        make_mesh('palm_leaf', leaf_vs, leaf_fs, 'palm_leaf', smooth=True)
    if leaf_hi_vs:
        make_mesh('palm_leaf_hi', leaf_hi_vs, leaf_hi_fs, 'palm_leaf_hi', smooth=True)
    for c in range(5 if level < 2 else 2):
        a = 2 * pi * c / 5 + 0.3
        blob('coconut', (top[0] + cos(a) * 0.21 * sc, top[1] + sin(a) * 0.21 * sc, top[2] - 0.16 * sc),
             (0.11 * sc, 0.11 * sc, 0.13 * sc), subdiv=[1, 0, 0][level], rough=0.10, seed=1650 + c)


def build_driftwood():
    sc = age_scale
    group('Log', (0, 0, 0))
    pts = [(-1.85 * sc, -0.18 * sc, 0.16 * sc), (-0.75 * sc, 0.12 * sc, 0.24 * sc),
           (0.45 * sc, -0.08 * sc, 0.19 * sc), (1.72 * sc, 0.26 * sc, 0.34 * sc)]
    tube('driftwood', pts, [0.22 * sc, 0.18 * sc, 0.15 * sc, 0.08 * sc], segs=[12, 7, 5][level], flare=0.22)
    proxy(0, 0.05, 0.22 * sc, 3.6 * sc, 0.68 * sc, 0.44 * sc)

    group('Branches', (0.8 * sc, 0.1, 0.25 * sc))
    tube('driftwood', [(0.45 * sc, -0.08 * sc, 0.20 * sc), (0.95 * sc, -0.58 * sc, 0.42 * sc), (1.35 * sc, -0.82 * sc, 0.56 * sc)],
         [0.09 * sc, 0.055 * sc, 0.025 * sc], segs=[7, 5, 4][level])
    tube('driftwood', [(-1.55 * sc, -0.12 * sc, 0.18 * sc), (-2.05 * sc, 0.38 * sc, 0.06 * sc)],
         [0.10 * sc, 0.03 * sc], segs=[6, 4, 4][level])


def build_reed():
    rng = np.random.default_rng(1801 + seed_arg)
    group('Stalks', (0, 0, 0))
    cnt = [28, 14, 7][level]
    plume_tips = []
    for i in range(cnt):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.45)
        bx, by = cos(a) * r, sin(a) * r
        h = rng.uniform(1.15, 2.05) * age_scale
        bend = rng.uniform(0.14, 0.42)
        tx, ty, tz = bx + cos(a) * bend, by + sin(a) * bend, h
        tube('reed_stem', [(bx, by, 0), (bx + cos(a) * bend * 0.35, by + sin(a) * bend * 0.35, h * 0.55), (tx, ty, tz)],
             [0.017, 0.013, 0.008], segs=max(4, [5, 4, 4][level]))
        if i % 2 == 0:
            plume_tips.append((tx, ty, tz, a))
    proxy(0, 0, 0.85 * age_scale, 0.9, 0.9, 1.7 * age_scale)

    group('Plumes', (0, 0, 1.45 * age_scale))
    for i, (tx, ty, tz, a) in enumerate(plume_tips):
        blob('reed_plume', (tx, ty, tz + 0.08), (0.048, 0.048, 0.17), subdiv=[1, 0, 0][level], rough=0.22, seed=1850 + i)


def build_seagrass():
    rng = np.random.default_rng(1901 + seed_arg)
    group('Bed', (0, 0, 0))
    rock_mesh('sand', (0, 0, 0.04), (0.50, 0.50, 0.09), subdiv=[2, 1, 0][level], rough=0.16, cuts=2, flat_bottom=True, seed=1905, smooth=True)
    proxy(0, 0, 0.06, 0.8, 0.8, 0.12)

    group('Blades', (0, 0, 0.06))
    cnt = [32, 15, 7][level]
    for i in range(cnt):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.34)
        blade('seagrass', (cos(a) * r, sin(a) * r, 0.04), a + rng.uniform(-0.6, 0.6),
              rng.uniform(0.55, 1.15) * age_scale, 0.028, rng.uniform(0.18, 0.46), twist=rng.uniform(-0.8, 0.8))


def build_coral_rock():
    sc = age_scale
    group('Rock', (0, 0, 0))
    rock_mesh('reef', (0, 0, 0.48 * sc), (1.35 * sc, 1.05 * sc, 0.72 * sc), subdiv=[3, 2, 1][level], rough=0.40, cuts=10, flat_bottom=True, strata=0.14, seed=2001 + seed_arg)
    rock_mesh('reef', (0.78 * sc, 0.36 * sc, 0.28 * sc), (0.72 * sc, 0.62 * sc, 0.42 * sc), subdiv=[2, 1, 1][level], rough=0.38, cuts=8, flat_bottom=True, seed=2009 + seed_arg)
    proxy(0.2 * sc, 0.1 * sc, 0.44 * sc, 2.5 * sc, 1.8 * sc, 0.9 * sc)

    group('Algae', (0, 0, 0.24 * sc))
    rock_mesh('moss', (-0.35 * sc, -0.25 * sc, 0.26 * sc), (0.68 * sc, 0.56 * sc, 0.22 * sc), subdiv=[2, 1, 0][level], rough=0.30, cuts=4, seed=2022 + seed_arg)
    rock_mesh('moss', (0.45 * sc, 0.28 * sc, 0.20 * sc), (0.52 * sc, 0.42 * sc, 0.18 * sc), subdiv=[1, 1, 0][level], rough=0.28, cuts=4, seed=2029 + seed_arg)


def build_sand_mound():
    rng = np.random.default_rng(2101 + seed_arg)
    group('Sand', (0, 0, 0))
    rock_mesh('sand', (0, 0, 0.16), (2.4, 1.75, 0.58), subdiv=[3, 2, 1][level], rough=0.16, cuts=2, flat_bottom=True, strata=0.05, seed=2107, smooth=True)
    proxy(0, 0, 0.24, 4.4, 3.2, 0.5)

    group('Details', (0, 0, 0.42))
    for i in range(8 if level < 2 else 3):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.35, 1.35)
        blade('dry_grass', (cos(a) * r, sin(a) * r * 0.72, 0.36), a, rng.uniform(0.38, 0.68), 0.024, 0.22)
    for i in range(6 if level < 2 else 2):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.4, 1.4)
        blob('shell', (cos(a) * r, sin(a) * r * 0.7, 0.30), (0.065, 0.048, 0.025), subdiv=0, rough=0.1, seed=2130 + i)


def build_tall_grass():
    rng = np.random.default_rng(2201 + seed_arg)
    group('BaseGrass', (0, 0, 0))
    rock_mesh('soil', (0, 0, 0.016), (0.34, 0.32, 0.036), subdiv=[2, 1, 0][level], rough=0.16, cuts=2, flat_bottom=True, seed=2203, smooth=True)
    cnt = [56, 24, 10][level]
    for i in range(cnt):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.25) ** 0.85
        blade('grass', (cos(a) * r, sin(a) * r, 0), a + rng.uniform(-0.45, 0.45),
              rng.uniform(0.48, 1.08) * age_scale, 0.024, rng.uniform(0.18, 0.52), twist=rng.uniform(-0.9, 0.9))
    proxy(0, 0, 0.45, 0.9, 0.9, 0.9)

    group('DryTips', (0, 0, 0.25))
    cnt2 = [24, 11, 5][level]
    for i in range(cnt2):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.22) ** 0.85
        blade('dry_grass', (cos(a) * r, sin(a) * r, 0), a + rng.uniform(-0.4, 0.4),
              rng.uniform(0.82, 1.34) * age_scale, 0.018, rng.uniform(0.24, 0.56), twist=rng.uniform(-0.7, 0.7))


def build_wild_grass():
    rng = np.random.default_rng(2301 + seed_arg)
    group('Core', (0, 0, 0))
    cnt = [38, 18, 8][level]
    for i in range(cnt):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.30)
        blade('grass', (cos(a) * r, sin(a) * r, 0), a, rng.uniform(0.20, 0.46), 0.024, rng.uniform(0.10, 0.26), twist=rng.uniform(-0.6, 0.6))
    proxy(0, 0, 0.2, 0.72, 0.72, 0.4)

    group('Outer', (0, 0, 0.05))
    cnt2 = [20, 9, 4][level]
    for i in range(cnt2):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.12, 0.42)
        blade('dry_grass' if i % 3 == 0 else 'grass', (cos(a) * r, sin(a) * r, 0), a,
              rng.uniform(0.18, 0.36), 0.022, rng.uniform(0.15, 0.30))


def build_fern():
    rng = np.random.default_rng(2401 + seed_arg)
    group('Crown', (0, 0, 0))
    rock_mesh('soil', (0, 0, 0.045), (0.16, 0.16, 0.075), subdiv=1, rough=0.22, cuts=3, flat_bottom=True, seed=2405, smooth=True)
    proxy(0, 0, 0.22, 1.1, 1.1, 0.44)

    group('Fronds', (0, 0, 0.08))
    n_f = [14, 9, 5][level]
    for i in range(n_f):
        a = 2 * pi * i / n_f + rng.uniform(-0.14, 0.14)
        ln = rng.uniform(0.55, 0.94) * age_scale
        blade('fern_leaf', (0, 0, 0.05), a, ln * 0.64, 0.085, ln * 0.80, segs=[7, 4, 2][level], twist=rng.uniform(-0.3, 0.3))


def build_clover():
    rng = np.random.default_rng(2501 + seed_arg)
    group('Patch', (0, 0, 0))
    rock_mesh('soil', (0, 0, 0.02), (0.58, 0.54, 0.045), subdiv=[2, 1, 0][level], rough=0.14, cuts=2, flat_bottom=True, seed=2504, smooth=True)
    proxy(0, 0, 0.06, 1.1, 1.0, 0.12)

    group('Leaves', (0, 0, 0.08))
    cnt = [32, 15, 7][level]
    for i in range(cnt):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.50)
        px, py = cos(a) * r, sin(a) * r
        hz = rng.uniform(0.06, 0.16)
        for p in range(3):
            pa = a + p * 2.094
            blob('clover', (px + cos(pa) * 0.036, py + sin(pa) * 0.036, hz),
                 (0.042, 0.038, 0.011), subdiv=0, rough=0.05, seed=2520 + i * 3 + p)


def build_wildflower():
    rng = np.random.default_rng(2601 + seed_arg)
    group('Grass', (0, 0, 0))
    for i in range([28, 12, 6][level]):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.36)
        blade('grass', (cos(a) * r, sin(a) * r, 0), a, rng.uniform(0.24, 0.44), 0.022, rng.uniform(0.10, 0.24))
    proxy(0, 0, 0.25, 0.85, 0.85, 0.5)

    group('Blossoms', (0, 0, 0.30))
    cols = ['flower_yellow', 'flower_white', 'flower_violet']
    for i in range([14, 7, 3][level]):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.05, 0.42)
        flower('grass', cols[i % 3], 'flower_yellow' if i % 3 else 'oak_bark',
               (cos(a) * r, sin(a) * r, 0), rng.uniform(0.32, 0.62), rng.uniform(0.055, 0.095), a, 2650 + i)


def build_fallen_leaves():
    rng = np.random.default_rng(2701 + seed_arg)
    group('Mound', (0, 0, 0))
    rock_mesh('leaf_brown', (0, 0, 0.05), (0.85, 0.72, 0.14), subdiv=[2, 1, 0][level], rough=0.28, cuts=4, flat_bottom=True, seed=2705, smooth=True)
    proxy(0, 0, 0.08, 1.6, 1.3, 0.16)

    group('Leaves', (0, 0, 0.09))
    cols = ['maple_orange', 'maple_gold', 'maple_red', 'leaf_brown']
    cnt = [56, 26, 12][level]
    for i in range(cnt):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.92)
        px, py = cos(a) * r, sin(a) * r * 0.82
        pz = max(0.015, 0.15 * (1.0 - (r / 0.95) ** 2)) + rng.uniform(0.0, 0.03)
        blob(cols[i % 4], (px, py, pz), (rng.uniform(0.075, 0.13), rng.uniform(0.048, 0.085), 0.014),
             subdiv=0, rough=0.14, seed=2730 + i)


def build_boulder_large():
    sc = age_scale
    group('MainRock', (0, 0, 0))
    rock_mesh('granite', (0, 0, 0.82 * sc), (1.75 * sc, 1.42 * sc, 1.18 * sc), subdiv=[4, 2, 1][level], rough=0.38, cuts=11, flat_bottom=True, strata=0.05, seed=2801 + seed_arg)
    proxy(0, 0, 0.82 * sc, 3.1 * sc, 2.5 * sc, 1.72 * sc)

    group('BaseRocks', (0.9 * sc, -0.5 * sc, 0.25 * sc))
    rock_mesh('granite_dark', (1.15 * sc, -0.65 * sc, 0.30 * sc), (0.68 * sc, 0.54 * sc, 0.44 * sc), subdiv=[3, 1, 0][level], rough=0.38, cuts=9, flat_bottom=True, seed=2815 + seed_arg)
    rock_mesh('granite_dark', (-1.05 * sc, 0.58 * sc, 0.24 * sc), (0.52 * sc, 0.48 * sc, 0.36 * sc), subdiv=[3, 1, 0][level], rough=0.36, cuts=8, flat_bottom=True, seed=2822 + seed_arg)


def build_boulder_flat():
    sc = age_scale
    group('SlabMain', (0, 0, 0))
    rock_mesh('slate', (0, 0, 0.16 * sc), (1.85 * sc, 1.32 * sc, 0.28 * sc), subdiv=[3, 2, 1][level], rough=0.28, cuts=9, flat_bottom=True, strata=0.18, seed=2901 + seed_arg)
    proxy(0, 0, 0.16 * sc, 3.5 * sc, 2.5 * sc, 0.34 * sc)

    group('SlabStep', (0.9 * sc, 0.45 * sc, 0.22 * sc))
    rock_mesh('granite', (-0.42 * sc, 0.22 * sc, 0.32 * sc), (1.05 * sc, 0.78 * sc, 0.16 * sc), subdiv=[2, 1, 0][level], rough=0.26, cuts=7, flat_bottom=True, strata=0.12, seed=2911 + seed_arg)


def build_cliff_chunk():
    sc = age_scale
    group('LowerCliff', (0, 0, 0))
    rock_mesh('slate', (0, 0, 1.35 * sc), (2.45 * sc, 1.65 * sc, 2.15 * sc), subdiv=[4, 2, 1][level], rough=0.38, cuts=12, flat_bottom=True, strata=0.22, seed=3001 + seed_arg)
    proxy(0, 0, 1.9 * sc, 4.4 * sc, 2.9 * sc, 3.8 * sc)

    group('UpperLedge', (0, -0.1 * sc, 2.8 * sc))
    rock_mesh('granite', (-0.25 * sc, 0.15 * sc, 3.05 * sc), (1.88 * sc, 1.38 * sc, 1.25 * sc), subdiv=[3, 1, 1][level], rough=0.36, cuts=10, flat_bottom=True, strata=0.16, seed=3012 + seed_arg)
    rock_mesh('moss', (-0.18 * sc, 0.10 * sc, 3.85 * sc), (1.42 * sc, 1.05 * sc, 0.22 * sc), subdiv=[2, 1, 0][level], rough=0.26, cuts=4, seed=3021 + seed_arg, smooth=True)


def build_scree_pile():
    rng = np.random.default_rng(3101 + seed_arg)
    group('Core', (0, 0, 0))
    rock_mesh('granite_dark', (0, 0, 0.28), (1.45, 1.22, 0.48), subdiv=[2, 1, 1][level], rough=0.36, cuts=9, flat_bottom=True, seed=3105)
    proxy(0, 0, 0.3, 2.8, 2.3, 0.62)

    group('Stones', (0, 0, 0.28))
    cnt = [28, 14, 7][level]
    for i in range(cnt):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.1, 1.28)
        px, py = cos(a) * r, sin(a) * r * 0.85
        sr = rng.uniform(0.14, 0.38)
        pz = max(sr * 0.52, 0.48 * max(0, 1 - (r / 1.35) ** 2))
        rock_mesh('granite' if i % 2 else 'slate', (px, py, pz), (sr, sr * 0.82, sr * 0.62),
                  subdiv=[2, 1, 0][level], rough=0.36, cuts=7, seed=3120 + i)


def build_mossy_rock():
    sc = age_scale
    group('Rock', (0, 0, 0))
    rock_mesh('granite_dark', (0, 0, 0.52 * sc), (1.25 * sc, 1.02 * sc, 0.78 * sc), subdiv=[3, 2, 1][level], rough=0.36, cuts=10, flat_bottom=True, seed=3201 + seed_arg)
    proxy(0, 0, 0.5 * sc, 2.3 * sc, 1.9 * sc, 1.08 * sc)

    group('Moss', (0, 0, 0.88 * sc))
    rock_mesh('moss', (-0.08 * sc, 0.04 * sc, 0.90 * sc), (0.98 * sc, 0.78 * sc, 0.24 * sc), subdiv=[2, 1, 0][level], rough=0.28, cuts=4, seed=3215 + seed_arg, smooth=True)
    rock_mesh('moss', (0.45 * sc, -0.32 * sc, 0.70 * sc), (0.48 * sc, 0.42 * sc, 0.20 * sc), subdiv=[1, 1, 0][level], rough=0.26, cuts=3, seed=3222 + seed_arg, smooth=True)


def build_alpine_shrub():
    sc = age_scale
    group('Branches', (0, 0, 0))
    for i in range(4 if level < 2 else 2):
        a = 2 * pi * i / 4 + 0.3
        tube('pine_bark', [(0, 0, 0), (cos(a) * 0.52 * sc, sin(a) * 0.52 * sc, 0.28 * sc),
                           (cos(a) * 0.92 * sc, sin(a) * 0.92 * sc, 0.46 * sc)],
             [0.08 * sc, 0.055 * sc, 0.03 * sc], segs=[7, 5, 4][level])
    proxy(0, 0, 0.36 * sc, 2.1 * sc, 2.1 * sc, 0.72 * sc)

    group('Needles', (0, 0, 0.48 * sc))
    leaf_card_cluster('alpine_needle', (0, 0, 0.46 * sc), 1.25 * sc, 1.15 * sc, 0.44 * sc, 110, 3330 + seed_arg, hi_mat='pine_needle_hi', card_size=0.30 * sc)


def build_stump():
    sc = age_scale
    group('Bark', (0, 0, 0))
    tube('oak_bark', [(0, 0, 0), (0, 0, 0.35 * sc), (0, 0, 0.68 * sc)], [0.46 * sc, 0.41 * sc, 0.37 * sc],
         segs=[18, 10, 6][level], flare=0.68, lobes=5)
    proxy(0, 0, 0.34 * sc, 1.1 * sc, 1.1 * sc, 0.68 * sc)

    group('CutFace', (0, 0, 0.68 * sc))
    disc('cut_wood', 0, 0, 0.675 * sc, 0.355 * sc, 0.032 * sc, segs=[20, 12, 6][level])
    if level == 0:
        rock_mesh('moss', (-0.28 * sc, 0.22 * sc, 0.44 * sc), (0.16 * sc, 0.14 * sc, 0.08 * sc), subdiv=2, rough=0.26, cuts=3, seed=3410, smooth=True)


def build_fallen_log():
    sc = age_scale
    group('Log', (0, 0, 0))
    tube('oak_bark', [(-1.95 * sc, 0, 0.31 * sc), (-0.65 * sc, 0.06 * sc, 0.30 * sc),
                      (0.75 * sc, -0.04 * sc, 0.29 * sc), (1.95 * sc, 0.02 * sc, 0.28 * sc)],
         [0.32 * sc, 0.30 * sc, 0.28 * sc, 0.26 * sc], segs=[16, 8, 5][level])
    proxy(0, 0, 0.30 * sc, 3.9 * sc, 0.68 * sc, 0.60 * sc)

    group('EndsAndMoss', (0, 0, 0.32 * sc))
    tube('cut_wood', [(-1.97 * sc, 0, 0.31 * sc), (-1.91 * sc, 0, 0.31 * sc)], [0.28 * sc, 0.28 * sc], segs=[14, 7, 5][level])
    tube('cut_wood', [(1.91 * sc, 0.02 * sc, 0.28 * sc), (1.97 * sc, 0.02 * sc, 0.28 * sc)], [0.23 * sc, 0.23 * sc], segs=[14, 7, 5][level])
    rock_mesh('moss', (-0.4 * sc, 0.04 * sc, 0.54 * sc), (0.85 * sc, 0.24 * sc, 0.10 * sc), subdiv=[2, 1, 0][level], rough=0.26, cuts=3, seed=3508, smooth=True)
    rock_mesh('moss', (0.85 * sc, -0.04 * sc, 0.52 * sc), (0.55 * sc, 0.22 * sc, 0.09 * sc), subdiv=[1, 1, 0][level], rough=0.26, cuts=3, seed=3516, smooth=True)


def build_branch_pile():
    rng = np.random.default_rng(3601 + seed_arg)
    group('LowerBranches', (0, 0, 0))
    for i in range(7 if level < 2 else 3):
        a = rng.uniform(0, 2 * pi)
        ln = rng.uniform(0.95, 1.85)
        z = 0.045 + i * 0.022
        tube('dead_bark', [(-cos(a) * ln * 0.5, -sin(a) * ln * 0.5, z),
                           (0.05 * (i % 3 - 1), 0.05, z + 0.06),
                           (cos(a) * ln * 0.5, sin(a) * ln * 0.5, z + 0.02)],
             [0.055, 0.042, 0.024], segs=[6, 4, 4][level])
    proxy(0, 0, 0.16, 1.8, 1.5, 0.34)

    group('UpperTwigs', (0, 0, 0.18))
    for i in range(8 if level < 2 else 3):
        a = rng.uniform(0, 2 * pi)
        ln = rng.uniform(0.75, 1.35)
        z = 0.14 + i * 0.025
        tube('oak_bark', [(-cos(a) * ln * 0.45, -sin(a) * ln * 0.45, z),
                          (cos(a) * ln * 0.45, sin(a) * ln * 0.45, z + 0.10)],
             [0.032, 0.014], segs=[5, 4, 4][level])


def build_mushroom_cluster():
    rng = np.random.default_rng(3701 + seed_arg)
    group('MossBase', (0, 0, 0))
    rock_mesh('moss', (0, 0, 0.05), (0.50, 0.44, 0.11), subdiv=[3, 2, 1][level], rough=0.22, cuts=3, flat_bottom=True, seed=3704, smooth=True)
    if level < 2:
        for i in range(10 if level == 0 else 4):
            a = rng.uniform(0, 2 * pi)
            r = rng.uniform(0.18, 0.42)
            blade('grass', (cos(a) * r, sin(a) * r, 0.04), a, rng.uniform(0.08, 0.18), 0.015, 0.06)
    proxy(0, 0, 0.22, 0.9, 0.8, 0.44)

    group('Mushrooms', (0, 0, 0.08))
    specs = [
        (0.0, 0.0, 0.36, 0.18, 'mushroom_cap', 0.03),
        (-0.18, 0.12, 0.27, 0.13, 'mushroom_cap', -0.025),
        (0.19, -0.08, 0.23, 0.11, 'mushroom_brown', 0.02),
        (0.06, 0.21, 0.18, 0.085, 'mushroom_brown', -0.015),
        (-0.14, -0.18, 0.15, 0.072, 'mushroom_cap', 0.015),
    ]
    if level == 2:
        specs = specs[:3]
    for i, (mx, my, mh, mr, cap_mat, lean) in enumerate(specs):
        tube('mushroom_stem', [(mx, my, 0.04), (mx + lean, my + lean * 0.5, 0.04 + mh * 0.55), (mx + lean * 0.6, my, 0.04 + mh)],
             [mr * 0.26, mr * 0.18, mr * 0.15], segs=[10, 6, 4][level], flare=0.22)
        lathe_mushroom_cap(cap_mat, 'mushroom_gill', (mx + lean * 0.6, my, 0.04 + mh - 0.02), mr, mr * 0.68,
                           spots=(cap_mat == 'mushroom_cap'), seed=3760 + i * 19)


def build_cattail():
    rng = np.random.default_rng(3801 + seed_arg)
    group('Leaves', (0, 0, 0))
    for i in range([22, 10, 5][level]):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(0.0, 0.28)
        blade('reed_stem', (cos(a) * r, sin(a) * r, 0), a, rng.uniform(0.85, 1.45), 0.034, rng.uniform(0.14, 0.36))
    proxy(0, 0, 0.78, 0.72, 0.72, 1.56)

    group('Heads', (0, 0, 1.2))
    cnt = [7, 4, 3][level]
    for i in range(cnt):
        a = 2 * pi * i / cnt + 0.2
        r = rng.uniform(0.04, 0.24)
        bx, by = cos(a) * r, sin(a) * r
        h = rng.uniform(1.32, 1.85)
        tube('reed_stem', [(bx, by, 0), (bx, by, h)], [0.018, 0.013], segs=max(4, [6, 4, 4][level]))
        disc('cattail_head', bx, by, h - 0.16, 0.044, 0.26, segs=[10, 6, 5][level])


def build_vine_cluster():
    rng = np.random.default_rng(3901 + seed_arg)
    group('Stems', (0, 0, 0))
    pts_list = []
    for k in range(5 if level < 2 else 3):
        x0 = -0.85 + k * 0.42 + rng.uniform(-0.08, 0.08)
        ln = rng.uniform(1.4, 2.35)
        pts = [(x0 + sin(t * 4.5 + k) * 0.12, cos(t * 3.1 + k) * 0.09, 2.4 - t * ln) for t in np.linspace(0, 1, [10, 6, 4][level])]
        tube('oak_bark', pts, [0.028 * (1 - 0.55 * (i / (len(pts) - 1))) for i in range(len(pts))], segs=[6, 4, 4][level])
        pts_list.append(pts)
    proxy(0, 0, 1.35, 2.0, 0.5, 2.3)

    group('Leaves', (0, 0, 1.4))
    for k, pts in enumerate(pts_list):
        for i, p in enumerate(pts):
            if level == 2 and i % 2 == 1:
                continue
            for side in (-1, 1):
                leaf_card_cluster('vine_leaf' if (i + k) % 3 else 'young_leaf',
                                  (p[0] + side * 0.10, p[1], p[2]), 0.10, 0.08, 0.07, 4, 3930 + k * 20 + i * 2 + (side > 0), card_size=0.14)


BUILDERS = {
    1: lambda: build_oak(False),
    2: lambda: build_oak(True),
    3: build_pine,
    4: build_birch,
    5: build_maple,
    6: build_dead_tree,
    7: build_street_tree,
    8: build_sakura,
    9: build_planter_tree,
    10: build_hedge,
    11: build_bush,
    12: build_flower_bed,
    13: build_palm,
    14: build_driftwood,
    15: build_reed,
    16: build_seagrass,
    17: build_coral_rock,
    18: build_sand_mound,
    19: build_tall_grass,
    20: build_wild_grass,
    21: build_fern,
    22: build_clover,
    23: build_wildflower,
    24: build_fallen_leaves,
    25: build_boulder_large,
    26: build_boulder_flat,
    27: build_cliff_chunk,
    28: build_scree_pile,
    29: build_mossy_rock,
    30: build_alpine_shrub,
    31: build_stump,
    32: build_fallen_log,
    33: build_branch_pile,
    34: build_mushroom_cluster,
    35: build_cattail,
    36: build_vine_cluster,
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
                uv.data[j].uv = (v[1 if ax == 0 else 0] * 0.42, v[1 if ax == 2 else 2] * 0.42)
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
    bg[0].default_value = (0.50, 0.64, 0.80, 1.0)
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
    box_mesh('stage', focus.x, focus.y, lo.z - 0.05 * size, 60 * size, 60 * size, 0.10 * size)
    lamps = []
    specs = [
        ((-0.88, -0.95, 1.42), 1.4, 0.72, 46.0, (1.0, 0.91, 0.77)),
        ((0.62, 0.78, 0.96), 1.15, 0.48, 25.0, (0.76, 0.88, 1.0)),
        ((1.05, -0.58, 0.62), 0.95, 0.45, 14.0, (0.78, 0.91, 1.0)),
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
    elev = 0.82 if idx in (22, 24, 26) else 0.34 if idx in (1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 15, 35, 36) else 0.48
    direction = Vector((-0.56 if night else 0.48, -1.0, elev))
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
    cam.data.ortho_scale = max(w / W, h / H) * max(W, H) * 1.14
    S.render.resolution_x = W
    S.render.resolution_y = H
    if night:
        bg[0].default_value = (0.09, 0.16, 0.28, 1.0)
        bg[1].default_value = 0.32
        lamps[0].energy *= 0.34
        lamps[0].color = (0.60, 0.76, 1.0)
        lamps[1].energy *= 0.44
        lamps[1].color = (0.40, 0.56, 0.88)
        lamps[2].energy *= 0.52
        lamps[2].color = (0.50, 0.68, 0.96)


def generate(i):
    global idx, name, out
    idx = i + 1
    name = catalog[i][0]
    suffix = ''
    if seed_arg != 0 or season != 'summer' or abs(age_scale - 1.0) > 1e-3:
        suffix = f'alt_s{seed_arg}_{season}_a{age_scale:.2f}'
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
