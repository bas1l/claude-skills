"""Headless Blender smoke test. Run: blender -b -P scripts/blender_shell_smoke.py -- <out.stl>
Builds a subdivided rounded box and exports a watertight STL (1 Blender unit = 1 mm). Template for organic or cosmetic
meshes: replace the box with the real shape, keep the export call. Use Blender only for shapes a B-rep kernel does badly
(subdivision, sculpt-like shells); precise parts stay in build123d."""
import sys

import bmesh
import bpy

out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
me = bpy.data.meshes.new("shell")
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new("shell", me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
ob.scale = (60.0, 25.0, 25.0)
bpy.ops.object.transform_apply(scale=True)
mod = ob.modifiers.new("sub", "SUBSURF")
mod.levels = 3
mod.render_levels = 3
bpy.ops.object.modifier_apply(modifier="sub")
bpy.ops.wm.stl_export(filepath=out, export_selected_objects=True, global_scale=1.0)
print("EXPORTED", out, len(ob.data.polygons), "faces")
