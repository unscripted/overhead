"""Build realistic aircraft models with Blender and export them as glTF binaries.

  pip install bpy==5.3.0 pillow          (Blender as a Python module; or run inside Blender)
  python blender/build.py B738 A20N       (some types; no arguments = every type in types.py)
  python blender/build.py --render B738   (also write a Cycles preview render)

Writes uncompressed files to blender/out/<ICAO>.glb; tools/build-hd-models.mjs then compresses
them into public/models/hd/. Conventions shared with the app: the root node is "aircraft", the
landing gear is in a node named "gear" (hidden in flight), and the tail uses a material named
"livery" (recolored per airline). Nose = glTF +Z, left wing = +X, up = +Y, meters.
"""
import math
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
import airliner  # noqa: E402
import heli  # noqa: E402
import types_table  # noqa: E402
import liveries  # noqa: E402

OUT = os.path.join(HERE, 'out')
TEX = os.path.join(OUT, 'tex')

# name: (base color sRGB, metallic, roughness, emission)
MATS = {
    'fuselage': ((1, 1, 1), 0.0, 0.32, None),
    'wing': ((1, 1, 1), 0.05, 0.42, None),
    'wing_lo': ((0.80, 0.81, 0.83), 0.05, 0.45, None),
    'hstab': ((0.86, 0.87, 0.88), 0.0, 0.38, None),
    'fairing': ((0.86, 0.87, 0.88), 0.0, 0.40, None),
    'hump': ((1, 1, 1), 0.0, 0.32, None),
    'livery': ((0.75, 0.1, 0.12), 0.0, 0.30, None),
    'nacelle': ((0.90, 0.905, 0.91), 0.05, 0.30, None),
    'pylon': ((0.84, 0.85, 0.86), 0.05, 0.40, None),
    'core': ((0.50, 0.51, 0.53), 0.6, 0.40, None),
    'metal_dark': ((0.22, 0.21, 0.20), 0.8, 0.45, None),
    'spinner': ((0.12, 0.12, 0.13), 0.6, 0.30, None),
    'fan': ((0.30, 0.31, 0.33), 0.9, 0.32, None),
    'fanface': ((0.02, 0.02, 0.025), 0.2, 0.7, None),
    'dark': ((0.03, 0.03, 0.035), 0.2, 0.7, None),
    'tire': ((0.035, 0.035, 0.035), 0.0, 0.85, None),
    'hub': ((0.62, 0.63, 0.65), 0.8, 0.35, None),
    'gearmetal': ((0.72, 0.73, 0.75), 0.6, 0.35, None),
    'antenna': ((0.18, 0.18, 0.2), 0.1, 0.5, None),
    'navR': ((1, 0.1, 0.08), 0, 0.3, (1, 0.08, 0.05)),
    'navG': ((0.1, 1, 0.3), 0, 0.3, (0.05, 1, 0.25)),
    'navW': ((1, 1, 1), 0, 0.3, (1, 1, 1)),
    'beacon': ((1, 0.15, 0.1), 0, 0.3, (1, 0.1, 0.05)),
    'glass': ((0.04, 0.05, 0.07), 0.3, 0.08, None),
    'blade': ((0.10, 0.10, 0.11), 0.3, 0.45, None),
    'bladetip': ((0.95, 0.80, 0.10), 0.1, 0.5, None),
    'paint': ((0.93, 0.935, 0.94), 0.0, 0.32, None),
    'paint2': ((0.80, 0.81, 0.83), 0.0, 0.40, None),
    'spinner_paint': ((0.9, 0.9, 0.91), 0.1, 0.3, None),
    'spinner_dark': ((0.08, 0.08, 0.09), 0.4, 0.35, None),
    'disc': ((0.12, 0.12, 0.13), 0.0, 0.6, None),
    'winglet': ((0.75, 0.1, 0.12), 0.0, 0.30, None),
}
BASE_MATS = dict(MATS)


def lin(c):
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def make_material(name, tex=None):
    base, metal, rough, emit = MATS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = name not in ('fan', 'disc')
    if name == 'disc':
        mat.surface_render_method = 'BLENDED'
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*lin(base), 1)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    if name == 'disc':
        bsdf.inputs['Alpha'].default_value = 0.10
    if emit:
        bsdf.inputs['Emission Color'].default_value = (*lin(emit), 1)
        bsdf.inputs['Emission Strength'].default_value = 1.0
    if tex:
        img = bpy.data.images.load(tex)
        node = nt.nodes.new('ShaderNodeTexImage')
        node.image = img
        nt.links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def to_blender(v):
    """Authoring (X fwd, Y left, Z up) -> Blender coordinates that export to glTF +Z fwd, +X left, +Y up."""
    v = np.asarray(v)
    return np.stack([v[:, 1], -v[:, 0], v[:, 2]], axis=1)


def make_object(part, mats, parent):
    if not part.faces:
        return None
    V = to_blender(np.vstack(part.verts) - part.origin)
    mesh = bpy.data.meshes.new(part.name)
    faces = [f for f, _ in part.faces]
    mesh.from_pydata(V.tolist(), [], faces)
    names = []
    for _, m in part.faces:
        if m not in names:
            names.append(m)
    for n in names:
        mesh.materials.append(mats[n])
    idx = [names.index(m) for _, m in part.faces]
    mesh.polygons.foreach_set('material_index', idx)
    uvl = mesh.uv_layers.new(name='UVMap')
    flat = [c for uvs in part.uvs for c in uvs]
    uvl.data.foreach_set('uv', np.array(flat, dtype=np.float32).reshape(-1))
    mesh.validate(clean_customdata=False)
    mesh.update()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(48))
    ob = bpy.data.objects.new(part.name, mesh)
    ob.location = to_blender(part.origin[None])[0]
    ob.parent = parent
    bpy.context.scene.collection.objects.link(ob)
    if part.spin:
        axis, rate = part.spin
        fps = 60
        frames = max(4, int(round(fps / abs(rate))))
        sc = bpy.context.scene
        sc.render.fps = fps
        sc.frame_start = 0
        sc.frame_end = max(sc.frame_end if sc.frame_end != 250 else 0, frames)
        ob.rotation_mode = 'XYZ'
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
        steps = 8
        for k in range(steps + 1):
            # authoring +X (forward) is Blender -Y
            ob.rotation_euler = (0, -math.copysign(2 * math.pi * k / steps, rate), 0)
            ob.keyframe_insert('rotation_euler', index=1, frame=frames * k / steps)
    return ob


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_scene(code, livery=None):
    """livery: an airline code from liveries.LIVERIES; the model is then painted in that scheme, with its
    fin textured (material "livery" stays white so the app's per-airline recolor has no effect)."""
    sp = types_table.spec(code)
    os.makedirs(TEX, exist_ok=True)
    MATS.clear()
    MATS.update(BASE_MATS)
    liv = liveries.LIVERIES[livery] if livery else None
    if liv:
        sp = dict(sp, full_uv=True, winglet_mat='winglet')
        for n, col in liv['mats'].items():
            MATS[n] = (col,) + MATS[n][1:]
        MATS['livery'] = ((1, 1, 1),) + MATS['livery'][1:]
    tag = f'{livery}_{code}' if liv else code
    if sp.get('kind') == 'heli':
        m = heli.build(sp)
        tex = {}
    else:
        m = airliner.build(sp)
        ftex = airliner.paint_fuselage(sp, m.info['F'], os.path.join(TEX, f'{tag}_fuselage.jpg'), liv)
        wtex = airliner.paint_wing(m, sp, os.path.join(TEX, f'{tag}_wing.jpg'), liv)
        tex = {'fuselage': ftex, 'wing': wtex}
        if liv:
            tex['livery'] = liv['fin'](m, sp, m.info['F'], os.path.join(TEX, f'{tag}_fin.jpg'))
    if sp['fus'].get('hump'):
        tex['hump'] = airliner.paint_hump(sp, m.info['F'], os.path.join(TEX, f'{code}_hump.jpg'))
    used = set(mt for p in m.parts.values() for _, mt in p.faces)
    mats = {}
    for n in used:
        mats[n] = make_material(n, tex.get(n))
    root = bpy.data.objects.new('aircraft', None)
    bpy.context.scene.collection.objects.link(root)
    for part in m.parts.values():
        make_object(part, mats, root)
    return m, sp


def export(code, path):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=True,
                              export_image_format='JPEG', export_jpeg_quality=86, export_texcoords=True,
                              export_normals=True, export_tangents=False, export_materials='EXPORT',
                              export_cameras=False, export_lights=False, export_animations=True,
                              export_extras=False, use_selection=False)


def render(code, path, views=('front34',)):
    import render as R
    R.render(code, path, views)


def main(argv):
    do_render = '--render' in argv
    livery = None
    if '--livery' in argv:
        i = argv.index('--livery')
        livery = argv[i + 1].upper()
        argv = argv[:i] + argv[i + 2:]
    codes = [a.upper() for a in argv if not a.startswith('--')]
    if livery:
        codes = codes or liveries.LIVERIES[livery]['types']
    codes = codes or types_table.codes()
    out = os.path.join(OUT, 'livery', livery) if livery else OUT
    os.makedirs(out, exist_ok=True)
    report = {}
    for code in codes:
        reset()
        m, sp = build_scene(code, livery)
        path = os.path.join(out, f'{code}.glb')
        export(code, path)
        report[code] = dict(gearLift=round(m.info['gearLift'], 3), tris=m.tris(), kb=os.path.getsize(path) // 1024)
        print(code, report[code], flush=True)
        if do_render:
            render(code, os.path.join(out, f'{code}.png'))
    with open(os.path.join(out, 'report.json'), 'w') as fh:
        json.dump(report, fh, indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])
