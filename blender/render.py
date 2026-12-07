"""Cycles preview renders of a built aircraft (studio lighting, ground shadow)."""
import math
import bpy
from mathutils import Vector


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


# camera direction (from the model) and lens per view; Blender frame: nose = -Y, left = +X, up = +Z
VIEWS = {
    'front34': ((-1.0, -1.25, 0.42), 50),
    'side': ((1.0, 0.0, 0.05), 50),
    'below': ((-0.55, -0.35, -1.0), 50),
    'top': ((0.35, 0.25, 1.0), 50),
    'rear34': ((1.0, 1.1, 0.35), 50),
    'nose': ((-0.35, -1.0, 0.05), 60),
    'closeup': ((-0.9, -1.0, 0.15), 120, (0.0, -0.36, 0.05), 0.5),
    'engine': ((-1.0, -0.8, -0.05), 120, (0.14, -0.08, -0.06), 0.42),
    'tail': ((1.0, 0.9, 0.25), 120, (0.0, 0.40, 0.25), 0.55),
}


def setup(size):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    world = bpy.data.worlds.new('w')
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes['Background']
    sky = nt.nodes.new('ShaderNodeTexSky')
    try:
        sky.sky_type = 'MULTIPLE_SCATTERING'
    except Exception:
        pass
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(200)
    nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.16
    sun = bpy.data.lights.new('sun', 'SUN')
    sun.energy = 2.4
    sun.angle = math.radians(2)
    so = bpy.data.objects.new('sun', sun)
    so.rotation_euler = (math.radians(42), math.radians(8), math.radians(205))
    sc.collection.objects.link(so)


def bounds():
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH':
            continue
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def render(code, path, views=('front34',), size=(1600, 1000)):
    setup(size)
    lo, hi = bounds()
    c = (lo + hi) / 2
    R = (hi - lo).length / 2
    # ground plane at the wheels
    bpy.ops.mesh.primitive_plane_add(size=R * 12, location=(c.x, c.y, lo.z))
    g = bpy.context.active_object
    gm = bpy.data.materials.new('ground')
    gm.use_nodes = True
    b = gm.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.10, 0.105, 0.11, 1)
    b.inputs['Roughness'].default_value = 0.9
    g.data.materials.append(gm)
    cam = bpy.data.cameras.new('cam')
    co = bpy.data.objects.new('cam', cam)
    bpy.context.scene.collection.objects.link(co)
    bpy.context.scene.camera = co
    outs = []
    for v in views:
        d, lens, *rest = VIEWS[v]
        tgt = c + Vector([(hi - lo)[k] * rest[0][k] for k in range(3)]) if rest else c
        zoom = rest[1] if rest else 1.0
        g.hide_render = v == 'below'
        cam.lens = lens
        dv = Vector(d).normalized()
        dist = R / math.tan(math.atan(18 / lens)) * 0.82 * zoom
        co.location = tgt + dv * dist
        look_at(co, tgt)
        p = path if len(views) == 1 else path.replace('.png', f'_{v}.png')
        bpy.context.scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        outs.append(p)
    return outs
