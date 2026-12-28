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

coat_arg = next((a[5:] for a in args if a.startswith('coat=')), '')
scale_arg = float(next((a[6:] for a in args if a.startswith('scale=')), '1.0'))
seed_arg = int(next((a[5:] for a in args if a.startswith('seed=')), '0'))
draft_mode = 'draft' in args
assert 0.55 <= scale_arg <= 1.5

C = B.context
C.preferences.filepaths.save_version = 0

PALETTE = {
    'shepherd_tan': ('9e7647', 'fur', 0.84, 0.0),
    'shepherd_dark': ('24201c', 'fur', 0.86, 0.0),
    'golden': ('c79652', 'fur', 0.80, 0.0),
    'shiba': ('c97f3b', 'fur', 0.82, 0.0),
    'cream': ('e5dfd1', 'fur', 0.82, 0.0),
    'tabby': ('8c6a4a', 'tabby', 0.84, 0.0),
    'black_fur': ('1b1d21', 'fur', 0.72, 0.0),
    'pigeon_gray': ('6e7680', 'feather', 0.78, 0.0),
    'pigeon_neck': ('3e6b62', 'feather', 0.58, 0.25),
    'white': ('eae8e2', 'feather', 0.76, 0.0),
    'gull_wing': ('929ba4', 'feather', 0.76, 0.0),
    'crow': ('181b21', 'feather', 0.56, 0.12),
    'eagle_brown': ('4e3625', 'feather', 0.78, 0.0),
    'duck_green': ('1f5c3e', 'feather', 0.56, 0.22),
    'duck_body': ('918373', 'feather', 0.80, 0.0),
    'beak_yellow': ('e0a828', 'gloss', 0.34, 0.0),
    'beak_orange': ('d96f24', 'gloss', 0.38, 0.0),
    'foot_red': ('b8412f', 'gloss', 0.52, 0.0),
    'comb_red': ('c22b26', 'gloss', 0.44, 0.0),
    'tuna_blue': ('365980', 'scale', 0.26, 0.28),
    'tuna_silver': ('cdd6de', 'scale', 0.24, 0.42),
    'clown_orange': ('e86522', 'scale', 0.30, 0.0),
    'shark_gray': ('5f6970', 'scale', 0.46, 0.05),
    'shark_belly': ('cfd4d6', 'scale', 0.48, 0.0),
    'turtle_shell': ('4a5c38', 'shell', 0.58, 0.0),
    'turtle_skin': ('65734b', 'scale', 0.62, 0.0),
    'crab_red': ('c74428', 'shell', 0.38, 0.0),
    'deer_tan': ('9a6d43', 'spotted', 0.82, 0.0),
    'fox_orange': ('c45b24', 'fur', 0.80, 0.0),
    'rabbit_gray': ('9b9081', 'fur', 0.88, 0.0),
    'boar_dark': ('47392f', 'fur', 0.90, 0.0),
    'bear_brown': ('573a25', 'fur', 0.88, 0.0),
    'cow_white': ('e6e2da', 'cow', 0.78, 0.0),
    'pig_pink': ('dfa7a0', 'scale', 0.68, 0.0),
    'horse_bay': ('683c23', 'fur', 0.70, 0.0),
    'chicken_body': ('b85e2a', 'feather', 0.80, 0.0),
    'squirrel_russet': ('9c5429', 'fur', 0.84, 0.0),
    'antler': ('d4c7ad', 'gloss', 0.62, 0.0),
    'hoof': ('24201c', 'gloss', 0.48, 0.0),
    'nose': ('1e1d20', 'gloss', 0.24, 0.0),
    'eye_dark': ('15171c', 'gloss', 0.08, 0.0),
    'eye_gold': ('d8a828', 'emissive', 0.14, 0.0),
    'stage': ('5b6064', 'stage', 0.90, 0.0),
}

PRIMARY_COATS = {
    'shepherd_tan', 'golden', 'shiba', 'tabby', 'black_fur', 'pigeon_gray', 'gull_wing',
    'eagle_brown', 'deer_tan', 'fox_orange', 'rabbit_gray', 'boar_dark', 'bear_brown',
    'horse_bay', 'squirrel_russet', 'chicken_body',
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


def height_to_normal(height, strength=2.2):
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
    if coat_arg and key in PRIMARY_COATS:
        h = coat_arg
    col_lin = np.array(hex_lin(h), dtype=np.float32)
    m = B.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get('Principled BSDF').inputs
    bs['Base Color'].default_value = (*col_lin, 1.0)
    m.diffuse_color = (*col_lin, 1.0)
    bs['Metallic'].default_value = metal
    bs['Roughness'].default_value = rough
    if kind == 'emissive':
        bs['Emission Color'].default_value = (*col_lin, 1.0)
        bs['Emission Strength'].default_value = 0.8

    if kind not in ('stage', 'gloss', 'emissive'):
        n = 128
        rng = np.random.default_rng(1401 + idx * 17 + sum(ord(c) for c in key) + seed_arg * 29)
        y, x = np.mgrid[:n, :n] / float(n)
        n_base = fbm(n, [4, 8, 16, 32], rng)
        img = np.broadcast_to(col_lin, (n, n, 3)).copy()
        height = n_base.copy()
        bump_str = 0.0
        if kind in ('fur', 'tabby', 'spotted', 'cow'):
            strand = np.sin(x * 64 * pi + n_base * 2.2) * 0.05
            height = strand + n_base * 0.30
            bump_str = 0.85
            img *= np.clip(0.93 + 0.15 * n_base + 0.03 * strand, 0.68, 1.16)[:, :, None]
            if kind == 'tabby':
                stripes = (np.sin(y * 16 * pi + n_base * 1.4) > 0.58)
                img[stripes] *= 0.48
            elif kind == 'spotted':
                for _ in range(18):
                    cx, cy, r = rng.random(), rng.random(), 0.03 + rng.random() * 0.035
                    dx = np.minimum(np.abs(x - cx), 1.0 - np.abs(x - cx))
                    dy = np.minimum(np.abs(y - cy), 1.0 - np.abs(y - cy))
                    img[dx * dx + dy * dy < r * r] = np.array(hex_lin('ebe4d4'))
            elif kind == 'cow':
                mask = n_base > 0.18
                img[mask] = np.array(hex_lin('1f2023'))
        elif kind == 'feather':
            barb = np.sin(y * 56 * pi + n_base * 2.0) * 0.04
            height = barb + n_base * 0.22
            bump_str = 0.75
            img *= np.clip(0.94 + 0.12 * n_base + 0.03 * barb, 0.70, 1.15)[:, :, None]
        elif kind == 'scale':
            pat = np.sin(x * 54 * pi) * np.sin(y * 54 * pi) * 0.12
            height = pat + n_base * 0.22
            bump_str = 1.2
            img *= np.clip(0.94 + 0.12 * n_base, 0.72, 1.14)[:, :, None]
        elif kind == 'shell':
            plate = np.abs(np.sin(x * 12 * pi + n_base * 0.4)) * np.abs(np.sin(y * 12 * pi + n_base * 0.4))
            height = plate * 0.6 + n_base * 0.3
            bump_str = 2.6
            img *= np.clip(0.84 + 0.30 * plate, 0.42, 1.18)[:, :, None]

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


def limb(mat_key, pts, radii, segs=None, ry_scale=1.0):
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


def ellip(mat_key, x, y, z, rx, ry, rz, subdiv=None, rot=(0, 0, 0)):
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


def cone(mat_key, x, y, z, r1, r2, h, rot=(0, 0, 0), segs=None):
    segs = segs or [16, 9, 5][level]
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=h)
    data = B.data.meshes.new(mat_key)
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:
        p.use_smooth = (len(p.vertices) == 4 and segs >= 8)
    o = link(mat_key, data)
    o.location = (x, y, z)
    o.rotation_euler = rot
    o.data.materials.append(material(mat_key))
    return o


def quadruped(
    coat, belly, leg_coat, ear_style='pointy', ear_mat=None,
    body_len=0.72, body_rx=0.14, body_rz=0.15, leg_h=0.42, leg_r=0.044,
    neck_len=0.18, neck_up=0.20, head_r=0.105, snout_len=0.10, snout_r=0.046,
    tail_style='straight', tail_mat=None, eye_mat='eye_dark',
    antlers=False, tusks=False, horns=False, mane=None, hoof=False, udder=False,
):
    s = scale_arg
    L, rx, rz, lh, lr = body_len * s, body_rx * s, body_rz * s, leg_h * s, leg_r * s
    zc = lh + rz * 0.72
    ear_m = ear_mat or coat
    tail_m = tail_mat or coat

    # Body
    group('Body', (0, 0, zc))
    ellip(coat, 0, 0, zc, rx, L * 0.54, rz, subdiv=[3, 2, 1][level])
    if belly != coat:
        ellip(belly, 0, 0, zc - rz * 0.24, rx * 0.84, L * 0.44, rz * 0.72, subdiv=[2, 1, 0][level])
    if udder:
        ellip('pig_pink', 0, L * 0.14, zc - rz * 0.88, rx * 0.46, L * 0.14, rz * 0.30, subdiv=1)

    # Neck & Head
    ny0, nz0 = -L * 0.36, zc + rz * 0.25
    ny1, nz1 = ny0 - neck_len * s, nz0 + neck_up * s
    group('Head', (0, ny1, nz1))
    limb(coat, [(0, ny0, nz0), (0, (ny0 + ny1) * 0.5, (nz0 + nz1) * 0.5), (0, ny1, nz1)],
         [rx * 0.72, rx * 0.58, head_r * s * 0.74])
    if mane:
        limb(mane, [(0, ny0 + 0.03 * s, nz0 + 0.06 * s), (0, (ny0 + ny1) * 0.5, (nz0 + nz1) * 0.5 + 0.08 * s), (0, ny1 + 0.04 * s, nz1 + 0.08 * s)],
             [rx * 0.38, rx * 0.34, rx * 0.24])
    hr = head_r * s
    ellip(coat, 0, ny1 - hr * 0.22, nz1 + hr * 0.12, hr * 0.92, hr * 1.12, hr * 0.92, subdiv=[2, 1, 1][level])
    if snout_len > 0:
        sn_y = ny1 - hr * 0.98 - snout_len * s * 0.42
        limb(belly if snout_r > 0.04 and coat == 'shiba' else ear_m if coat == 'shepherd_tan' else coat,
             [(0, ny1 - hr * 0.78, nz1 + hr * 0.02), (0, sn_y, nz1 - hr * 0.08)],
             [snout_r * s * 1.25, snout_r * s * 0.88])
        ellip('pig_pink' if coat == 'pig_pink' else 'nose', 0, sn_y - snout_r * s * 0.45, nz1 - hr * 0.06,
              snout_r * s * 0.58, snout_r * s * 0.42, snout_r * s * 0.45, subdiv=1)
    # Eyes
    for side in (-1, 1):
        ellip(eye_mat, side * hr * 0.62, ny1 - hr * 0.82, nz1 + hr * 0.30, hr * 0.15, hr * 0.12, hr * 0.16, subdiv=0)
    # Ears
    for side in (-1, 1):
        ex = side * hr * 0.62
        if ear_style == 'pointy':
            cone(ear_m, ex, ny1 + hr * 0.05, nz1 + hr * 1.05, hr * 0.34, hr * 0.04, hr * 0.78, rot=(-0.18, -side * 0.22, 0))
        elif ear_style == 'floppy':
            ellip(ear_m, side * hr * 0.92, ny1 - hr * 0.05, nz1 - hr * 0.18, hr * 0.22, hr * 0.32, hr * 0.62, subdiv=1, rot=(0.1, side * 0.25, 0))
        elif ear_style == 'long':
            ellip(ear_m, ex * 0.78, ny1 + hr * 0.28, nz1 + hr * 1.48, hr * 0.26, hr * 0.18, hr * 1.15, subdiv=1, rot=(0.24, side * 0.18, 0))
        elif ear_style == 'round':
            ellip(ear_m, side * hr * 0.76, ny1 + hr * 0.08, nz1 + hr * 0.84, hr * 0.32, hr * 0.18, hr * 0.30, subdiv=1)
        elif ear_style == 'cow':
            ellip(ear_m, side * hr * 1.02, ny1 + hr * 0.05, nz1 + hr * 0.28, hr * 0.44, hr * 0.20, hr * 0.18, subdiv=1)
    if antlers:
        for side in (-1, 1):
            ax, ay, az = side * hr * 0.36, ny1 + hr * 0.12, nz1 + hr * 0.85
            p1 = (ax + side * 0.14 * s, ay + 0.04 * s, az + 0.22 * s)
            p2 = (ax + side * 0.24 * s, ay - 0.04 * s, az + 0.46 * s)
            limb('antler', [(ax, ay, az), p1, p2], [0.018 * s, 0.013 * s, 0.008 * s], segs=6)
            limb('antler', [p1, (p1[0] - side * 0.04 * s, p1[1] - 0.14 * s, p1[2] + 0.12 * s)], [0.011 * s, 0.006 * s], segs=5)
            limb('antler', [p1, (p1[0] + side * 0.12 * s, p1[1] + 0.06 * s, p1[2] + 0.16 * s)], [0.010 * s, 0.006 * s], segs=5)
    if horns:
        for side in (-1, 1):
            limb('antler', [(side * hr * 0.55, ny1 + hr * 0.05, nz1 + hr * 0.65),
                            (side * hr * 1.15, ny1 - hr * 0.10, nz1 + hr * 1.05)], [0.028 * s, 0.010 * s], segs=6)
    if tusks:
        for side in (-1, 1):
            limb('antler', [(side * snout_r * s * 0.68, ny1 - hr * 1.12, nz1 - hr * 0.18),
                            (side * snout_r * s * 1.08, ny1 - hr * 1.48, nz1 + hr * 0.08)], [0.018 * s, 0.005 * s], segs=6)

    # Legs (rounded hip/shoulder blend!)
    group('Legs', (0, 0, lh * 0.5))
    lx_off = rx * 0.58
    for sy_f, y_pos in ((-1, -L * 0.33), (1, L * 0.33)):
        for sx in (-1, 1):
            top = (sx * lx_off, y_pos, zc - rz * 0.06)
            mid = (sx * lx_off, y_pos + (0.04 * s if sy_f > 0 else -0.02 * s), lh * 0.52)
            bot = (sx * lx_off, y_pos, lr * 0.55)
            ellip(leg_coat, top[0], top[1], top[2] - lr * 0.25, lr * 1.48, lr * 1.56, lr * 1.56, subdiv=1)
            limb(leg_coat, [top, mid, bot], [lr * 1.38, lr * 0.94, lr * 0.76])
            ellip('hoof' if hoof else leg_coat, bot[0], bot[1] - lr * 0.25, lr * 0.42, lr * 0.88, lr * 1.18, lr * 0.55, subdiv=0)

    # Tail
    group('Tail', (0, L * 0.50, zc))
    ty0, tz0 = L * 0.46, zc + rz * 0.12
    if tail_style == 'straight':
        limb(tail_m, [(0, ty0, tz0), (0, ty0 + L * 0.28, tz0 - L * 0.16), (0, ty0 + L * 0.44, tz0 - L * 0.32)], [lr * 0.95, lr * 0.82, lr * 0.42])
    elif tail_style == 'curled':
        pts = [
            (0, ty0, tz0),
            (0, ty0 + L * 0.14, tz0 + L * 0.08),
            (0, ty0 + L * 0.18, tz0 + L * 0.22),
            (0, ty0 + L * 0.06, tz0 + L * 0.30),
            (0, ty0 - L * 0.06, tz0 + L * 0.24),
        ]
        limb(tail_m, pts, [lr * 0.95, lr * 0.88, lr * 0.82, lr * 0.72, lr * 0.45])
    elif tail_style == 'bushy':
        limb(tail_m, [(0, ty0, tz0), (0, ty0 + L * 0.32, tz0 + L * 0.12), (0, ty0 + L * 0.52, tz0 - L * 0.04)], [lr * 1.45, lr * 1.95, lr * 0.65])
    elif tail_style == 'squirrel':
        pts = [
            (0, ty0, tz0),
            (0, ty0 + L * 0.22, tz0 + L * 0.12),
            (0, ty0 + L * 0.34, tz0 + L * 0.36),
            (0, ty0 + L * 0.30, tz0 + L * 0.66),
            (0, ty0 + L * 0.14, tz0 + L * 0.92),
            (0, ty0 - L * 0.08, tz0 + L * 0.98),
        ]
        limb(tail_m, pts, [lr * 1.35, lr * 1.95, lr * 2.45, lr * 2.45, lr * 1.95, lr * 0.85])
    elif tail_style == 'pom':
        ellip(belly, 0, ty0 + 0.02 * s, tz0, lr * 1.25, lr * 1.25, lr * 1.18, subdiv=1)
    elif tail_style == 'cow':
        limb(tail_m, [(0, ty0, tz0), (0, ty0 + L * 0.12, tz0 - lh * 0.45), (0, ty0 + L * 0.14, tz0 - lh * 0.78)], [lr * 0.48, lr * 0.34, lr * 0.62])
    elif tail_style == 'cat':
        limb(tail_m, [(0, ty0, tz0), (0, ty0 + L * 0.24, tz0 + L * 0.18), (0, ty0 + L * 0.36, tz0 + L * 0.44), (0, ty0 + L * 0.30, tz0 + L * 0.62)],
             [lr * 0.82, lr * 0.72, lr * 0.65, lr * 0.52])
    elif tail_style == 'pig':
        limb(tail_m, [(0, ty0, tz0), (0.025 * s, ty0 + 0.05 * s, tz0 + 0.04 * s), (-0.015 * s, ty0 + 0.08 * s, tz0 + 0.08 * s)], [lr * 0.42, lr * 0.34, lr * 0.22])

    proxy(0, 0, (zc + rz) * 0.5, rx * 2.4, L * 1.35, zc + rz)


def bird(body_mat, head_mat, wing_mat, beak_mat, foot_mat, size=0.22, wings_spread=False, comb=False):
    s = size * scale_arg
    zc = s * (1.2 if wings_spread else 1.15)
    group('Body', (0, 0, zc))
    ellip(body_mat, 0, 0, zc, s * 0.52, s * 0.88, s * 0.52, subdiv=[2, 2, 1][level], rot=(0.24, 0, 0))

    group('Head', (0, -s * 0.65, zc + s * 0.55))
    ellip(head_mat, 0, -s * 0.62, zc + s * 0.56, s * 0.34, s * 0.36, s * 0.32, subdiv=2)
    cone(beak_mat, 0, -s * 1.06, zc + s * 0.50, s * 0.14, s * 0.02, s * 0.44, rot=(pi * 0.5 + 0.15, 0, 0))
    for side in (-1, 1):
        ellip('eye_dark', side * s * 0.22, -s * 0.82, zc + s * 0.62, s * 0.06, s * 0.05, s * 0.06, subdiv=0)
    if comb:
        ellip('comb_red', 0, -s * 0.62, zc + s * 0.90, s * 0.08, s * 0.24, s * 0.16, subdiv=1)

    group('Wings', (0, 0, zc + s * 0.12))
    for side in (-1, 1):
        if wings_spread:
            ellip(wing_mat, side * s * 1.55, 0.0, zc + s * 0.28, s * 1.25, s * 0.48, s * 0.09, subdiv=2, rot=(0.1, -side * 0.18, -side * 0.16))
        else:
            ellip(wing_mat, side * s * 0.48, s * 0.08, zc + s * 0.06, s * 0.16, s * 0.66, s * 0.32, subdiv=1, rot=(0.24, side * 0.12, 0))

    group('Tail', (0, s * 0.88, zc - s * 0.10))
    ellip(wing_mat, 0, s * 1.02, zc - s * 0.10, s * 0.34, s * 0.56, s * 0.08, subdiv=1, rot=(0.18 if not comb else -0.68, 0, 0))

    if not wings_spread:
        group('Legs', (0, 0, zc * 0.35))
        for side in (-1, 1):
            limb(foot_mat, [(side * s * 0.22, s * 0.05, zc - s * 0.35), (side * s * 0.22, s * 0.02, s * 0.06)], [s * 0.055, s * 0.045], segs=6)
            ellip(foot_mat, side * s * 0.22, -s * 0.08, s * 0.04, s * 0.12, s * 0.18, s * 0.035, subdiv=0)

    proxy(0, 0, zc, s * (4.8 if wings_spread else 1.2), s * 2.2, zc + s)


def fish(body_mat, belly_mat, fin_mat, length=1.0, height=0.28, width=0.16, shark=False, stripes=False):
    s = scale_arg
    L, H, W = length * s, height * s, width * s
    zc = H * 0.85
    group('Body', (0, 0, zc))
    ellip(body_mat, 0, 0, zc, W * 0.5, L * 0.52, H * 0.5, subdiv=[3, 2, 1][level])
    ellip(belly_mat, 0, -L * 0.02, zc - H * 0.16, W * 0.44, L * 0.44, H * 0.34, subdiv=2)
    if stripes:
        for y_off in (-0.22, 0.04, 0.28):
            t_y = abs(y_off) / 0.52
            r_scale = math.sqrt(max(0.08, 1.0 - t_y * t_y)) * 1.03
            ellip('white', 0, y_off * L, zc, W * 0.50 * r_scale, L * 0.055, H * 0.50 * r_scale, subdiv=2)
    for side in (-1, 1):
        ellip('eye_dark', side * W * 0.38, -L * 0.32, zc + H * 0.10, W * 0.12, W * 0.12, W * 0.12, subdiv=0)

    group('Fins', (0, 0, zc))
    # Dorsal fin
    cone(fin_mat, 0, -L * 0.02, zc + H * (0.72 if shark else 0.55), W * 0.25, W * 0.04, H * (0.68 if shark else 0.38), rot=(-0.38, 0, 0))
    for side in (-1, 1):
        ellip(fin_mat, side * W * 0.68, -L * 0.14, zc - H * 0.14, W * 0.42, L * 0.14, H * 0.06, subdiv=1, rot=(0.15, side * 0.35, -side * 0.42))

    group('Tail', (0, L * 0.52, zc))
    ellip(fin_mat, 0, L * 0.58, zc + H * 0.20, W * 0.08, L * 0.12, H * 0.40, subdiv=2, rot=(-0.52, 0, 0))
    ellip(fin_mat, 0, L * 0.56, zc - H * 0.16, W * 0.08, L * 0.11, H * 0.30, subdiv=2, rot=(0.52, 0, 0))
    proxy(0, 0, zc, W * 1.8, L * 1.35, H * 1.4)


def sea_turtle():
    s = scale_arg
    group('Shell', (0, 0, 0.20 * s))
    ellip('turtle_shell', 0, 0, 0.22 * s, 0.38 * s, 0.48 * s, 0.16 * s, subdiv=[3, 2, 1][level])
    ellip('cream', 0, 0, 0.11 * s, 0.34 * s, 0.42 * s, 0.08 * s, subdiv=2)

    group('Head', (0, -0.54 * s, 0.18 * s))
    limb('turtle_skin', [(0, -0.38 * s, 0.18 * s), (0, -0.58 * s, 0.20 * s)], [0.09 * s, 0.085 * s])
    ellip('turtle_skin', 0, -0.62 * s, 0.21 * s, 0.095 * s, 0.12 * s, 0.085 * s, subdiv=2)
    for side in (-1, 1):
        ellip('eye_dark', side * 0.068 * s, -0.68 * s, 0.23 * s, 0.018 * s, 0.018 * s, 0.018 * s, subdiv=0)

    group('Flippers', (0, 0, 0.12 * s))
    for side in (-1, 1):
        ellip('turtle_skin', side * 0.48 * s, -0.22 * s, 0.12 * s, 0.28 * s, 0.11 * s, 0.036 * s, subdiv=1, rot=(0, 0, -side * 0.45))
        ellip('turtle_skin', side * 0.34 * s, 0.36 * s, 0.10 * s, 0.16 * s, 0.08 * s, 0.032 * s, subdiv=1, rot=(0, 0, side * 0.65))
    proxy(0, 0, 0.20 * s, 1.48 * s, 1.24 * s, 0.38 * s)


def crab():
    s = scale_arg
    group('Body', (0, 0, 0.10 * s))
    ellip('crab_red', 0, 0, 0.11 * s, 0.18 * s, 0.13 * s, 0.068 * s, subdiv=2)
    for side in (-1, 1):
        cone('crab_red', side * 0.06 * s, -0.11 * s, 0.165 * s, 0.012 * s, 0.008 * s, 0.055 * s)
        ellip('eye_dark', side * 0.06 * s, -0.11 * s, 0.195 * s, 0.016 * s, 0.016 * s, 0.016 * s, subdiv=0)

    group('Claws', (0, -0.14 * s, 0.10 * s))
    for side in (-1, 1):
        limb('crab_red', [(side * 0.14 * s, -0.06 * s, 0.10 * s), (side * 0.24 * s, -0.18 * s, 0.11 * s)], [0.022 * s, 0.028 * s])
        ellip('crab_red', side * 0.24 * s, -0.22 * s, 0.11 * s, 0.048 * s, 0.064 * s, 0.038 * s, subdiv=1)

    group('Legs', (0, 0, 0.06 * s))
    for side in (-1, 1):
        for i in range(4):
            y = -0.04 * s + i * 0.045 * s
            limb('crab_red', [(side * 0.14 * s, y, 0.09 * s), (side * 0.26 * s, y + 0.02 * s, 0.08 * s), (side * 0.30 * s, y + 0.03 * s, 0.01 * s)],
                 [0.014 * s, 0.011 * s, 0.006 * s], segs=5)
    proxy(0, -0.04 * s, 0.10 * s, 0.64 * s, 0.44 * s, 0.22 * s)


BUILDERS = {
    1: lambda: quadruped('shepherd_tan', 'shepherd_tan', 'shepherd_tan', ear_style='pointy', ear_mat='shepherd_dark', body_len=0.72, body_rx=0.14, body_rz=0.15, leg_h=0.40, neck_len=0.16, neck_up=0.18, head_r=0.10, snout_len=0.11, tail_style='bushy', tail_mat='shepherd_dark'),
    2: lambda: quadruped('golden', 'golden', 'golden', ear_style='floppy', body_len=0.72, body_rx=0.15, body_rz=0.15, leg_h=0.38, neck_len=0.15, neck_up=0.16, head_r=0.102, snout_len=0.095, tail_style='bushy'),
    3: lambda: quadruped('shiba', 'cream', 'shiba', ear_style='pointy', body_len=0.52, body_rx=0.125, body_rz=0.125, leg_h=0.28, leg_r=0.034, neck_len=0.12, neck_up=0.14, head_r=0.092, snout_len=0.075, snout_r=0.036, tail_style='curled'),
    4: lambda: quadruped('tabby', 'cream', 'tabby', ear_style='pointy', body_len=0.42, body_rx=0.088, body_rz=0.088, leg_h=0.22, leg_r=0.026, neck_len=0.08, neck_up=0.10, head_r=0.068, snout_len=0.042, snout_r=0.028, tail_style='cat', eye_mat='eye_gold'),
    5: lambda: quadruped('black_fur', 'black_fur', 'black_fur', ear_style='pointy', body_len=0.43, body_rx=0.084, body_rz=0.086, leg_h=0.23, leg_r=0.025, neck_len=0.08, neck_up=0.11, head_r=0.066, snout_len=0.040, snout_r=0.026, tail_style='cat', eye_mat='eye_gold'),
    6: lambda: bird('pigeon_gray', 'pigeon_neck', 'pigeon_gray', 'nose', 'foot_red', size=0.18),
    7: lambda: bird('white', 'white', 'gull_wing', 'beak_yellow', 'foot_red', size=0.24),
    8: lambda: bird('crow', 'crow', 'crow', 'nose', 'nose', size=0.22),
    9: lambda: bird('eagle_brown', 'white', 'eagle_brown', 'beak_yellow', 'beak_yellow', size=0.38, wings_spread=True),
    10: lambda: bird('duck_body', 'duck_green', 'duck_body', 'beak_orange', 'beak_orange', size=0.24),
    11: lambda: fish('tuna_blue', 'tuna_silver', 'tuna_blue', length=1.18, height=0.34, width=0.20),
    12: lambda: fish('clown_orange', 'clown_orange', 'clown_orange', length=0.34, height=0.16, width=0.08, stripes=True),
    13: lambda: fish('shark_gray', 'shark_belly', 'shark_gray', length=2.40, height=0.52, width=0.38, shark=True),
    14: sea_turtle,
    15: crab,
    16: lambda: quadruped('deer_tan', 'cream', 'deer_tan', ear_style='pointy', body_len=1.08, body_rx=0.20, body_rz=0.22, leg_h=0.72, leg_r=0.042, neck_len=0.28, neck_up=0.36, head_r=0.115, snout_len=0.14, snout_r=0.048, tail_style='pom', antlers=True, hoof=True),
    17: lambda: quadruped('fox_orange', 'cream', 'shepherd_dark', ear_style='pointy', ear_mat='shepherd_dark', body_len=0.54, body_rx=0.105, body_rz=0.11, leg_h=0.29, leg_r=0.028, neck_len=0.12, neck_up=0.14, head_r=0.082, snout_len=0.095, snout_r=0.032, tail_style='bushy', tail_mat='fox_orange'),
    18: lambda: quadruped('rabbit_gray', 'cream', 'rabbit_gray', ear_style='long', body_len=0.34, body_rx=0.098, body_rz=0.105, leg_h=0.14, leg_r=0.032, neck_len=0.05, neck_up=0.08, head_r=0.072, snout_len=0.03, snout_r=0.032, tail_style='pom'),
    19: lambda: quadruped('boar_dark', 'boar_dark', 'boar_dark', ear_style='pointy', body_len=1.02, body_rx=0.25, body_rz=0.26, leg_h=0.40, leg_r=0.058, neck_len=0.14, neck_up=0.08, head_r=0.155, snout_len=0.18, snout_r=0.068, tail_style='straight', tusks=True, hoof=True),
    20: lambda: quadruped('bear_brown', 'bear_brown', 'bear_brown', ear_style='round', body_len=1.38, body_rx=0.34, body_rz=0.34, leg_h=0.56, leg_r=0.095, neck_len=0.18, neck_up=0.14, head_r=0.185, snout_len=0.16, snout_r=0.076, tail_style='pom'),
    21: lambda: quadruped('cow_white', 'cow_white', 'cow_white', ear_style='cow', body_len=1.68, body_rx=0.34, body_rz=0.36, leg_h=0.72, leg_r=0.068, neck_len=0.24, neck_up=0.16, head_r=0.17, snout_len=0.16, snout_r=0.084, tail_style='cow', horns=True, hoof=True, udder=True),
    22: lambda: quadruped('pig_pink', 'pig_pink', 'pig_pink', ear_style='floppy', body_len=0.98, body_rx=0.25, body_rz=0.24, leg_h=0.34, leg_r=0.054, neck_len=0.10, neck_up=0.06, head_r=0.145, snout_len=0.12, snout_r=0.066, tail_style='pig', hoof=True),
    23: lambda: quadruped('horse_bay', 'horse_bay', 'shepherd_dark', ear_style='pointy', body_len=1.72, body_rx=0.30, body_rz=0.32, leg_h=0.98, leg_r=0.058, neck_len=0.42, neck_up=0.52, head_r=0.155, snout_len=0.22, snout_r=0.072, tail_style='cow', tail_mat='shepherd_dark', mane='shepherd_dark', hoof=True),
    24: lambda: bird('chicken_body', 'chicken_body', 'shepherd_tan', 'beak_yellow', 'beak_yellow', size=0.24, comb=True),
    25: lambda: quadruped('squirrel_russet', 'cream', 'squirrel_russet', ear_style='pointy', body_len=0.24, body_rx=0.065, body_rz=0.068, leg_h=0.10, leg_r=0.022, neck_len=0.04, neck_up=0.06, head_r=0.052, snout_len=0.025, snout_r=0.022, tail_style='squirrel'),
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
        seen = hull if hull else [(0, 0, 0.35, 0.5, 0.8, 0.7)]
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
                uv.data[j].uv = (v[1 if ax == 0 else 0] * 1.6, v[1 if ax == 2 else 2] * 1.6)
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
    bg[0].default_value = (0.54, 0.59, 0.65, 1.0)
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
    size = max(max(hi - lo), 0.25)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 60 * size, v.co.y * 60 * size, v.co.z * 0.1 * size))
    sd = B.data.meshes.new('stage')
    bm.to_mesh(sd)
    bm.free()
    so = link('stage', sd)
    so.location = (focus.x, focus.y, lo.z - 0.05 * size)
    so.data.materials.append(material('stage'))
    lamps = []
    specs = [
        ((-0.86, -0.98, 1.32), 1.4, 0.72, 46.0, (1.0, 0.92, 0.82)),
        ((0.68, 0.78, 0.92), 1.15, 0.48, 24.0, (0.78, 0.88, 1.0)),
        ((1.05, -0.55, 0.62), 0.95, 0.42, 14.0, (0.82, 0.92, 1.0)),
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
    direction = Vector((-1.15 if night else 1.08, -0.68, 0.42 if idx in (14, 15) else 0.28))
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
    cam.data.ortho_scale = max(w / W, h / H) * max(W, H) * 1.16
    S.render.resolution_x = W
    S.render.resolution_y = H
    if night:
        bg[0].default_value = (0.08, 0.12, 0.22, 1.0)
        bg[1].default_value = 0.26
        lamps[0].energy *= 0.34
        lamps[0].color = (0.60, 0.76, 1.0)
        lamps[1].energy *= 0.44
        lamps[1].color = (0.42, 0.58, 0.90)
        lamps[2].energy *= 0.50
        lamps[2].color = (0.50, 0.68, 0.96)
        if 'eye_gold' in mats:
            mats['eye_gold'].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value = 4.5


def generate(i):
    global idx, name, out
    idx = i + 1
    name = catalog[i][0]
    suffix = ''
    if coat_arg or seed_arg != 0 or abs(scale_arg - 1.0) > 1e-3:
        suffix = f'alt_{coat_arg or "c"}_s{scale_arg:.2f}_{seed_arg}'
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
