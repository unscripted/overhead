"""Render transparent aircraft thumbnails. Run blender -b -P blender/thumbs.py."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build
import render
import bpy
from mathutils import Vector

public = os.path.join(build.HERE, '..', 'public')
with open(os.path.join(public, 'models', 'manifest.json')) as manifest:
    types = json.load(manifest)['hd']
for code in types:
    path = os.path.join(public, 'thumbs', code + '.webp')
    if os.path.exists(path):
        continue
    build.reset()
    build.build_scene(code)
    gear = bpy.data.objects.get('gear')
    if gear:
        gear.hide_render = True
    render.setup((240, 144))
    scene = bpy.context.scene
    scene.cycles.samples = 10
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'WEBP'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.quality = 92
    cam = bpy.data.cameras.new('cam')
    cam.type = 'ORTHO'
    scene.camera = ob = bpy.data.objects.new('cam', cam)
    scene.collection.objects.link(ob)
    ob.location = Vector((-100, -74, 46))
    render.look_at(ob, (0, 0, 0))
    bpy.context.view_layer.update()
    transform = ob.matrix_world.inverted()
    points = [transform @ obj.matrix_world @ v.co for obj in scene.objects
              if obj.type == 'MESH' and not obj.hide_render for v in obj.data.vertices]
    left, right = min(v.x for v in points), max(v.x for v in points)
    low, high = min(v.y for v in points), max(v.y for v in points)
    cam.ortho_scale = max(right-left, (high-low)/0.6)*1.04
    ob.location += ob.matrix_world.to_3x3() @ Vector(((left+right)/2, (low+high)/2, 0))
    cam.clip_end = 500
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
