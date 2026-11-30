"""Rigged base avatar with separate garments that follow every pose (Blender only).

Generic body built from a proportion skeleton (Skin modifier), an armature with
automatic weights, and template garments cut from the body surface so they share
its bone weights. A top texture atlas (left half = front, right half = back) is
projected onto the top, so a real garment's flat-lay photos can be dropped in later.
Not a scan, not cloth simulation: garment shape comes from the template.

$BLENDER --background --factory-startup --python rig_avatar.py -- --output DIR
    [--body-json body.json] [--top-texture atlas.png] [--bottom-texture atlas.png]
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# Proportions for a 1.68 m reference figure; widths are half-widths (m), scaled later.
DEFAULT_BODY = {'height_m': 1.68, 'shoulder_half_m': 0.165, 'chest_half_m': 0.145, 'waist_half_m': 0.12,
                'hip_half_m': 0.165, 'thigh_radius_m': 0.085}
POSES = ['a_pose', 'hand_on_hip', 'walk', 'wave']
HOLD = 24  # frames each pose is held (1 s at 24 fps)


def skeleton(b):
    """name: (position, (radius_x, radius_y)); character faces -Y, left side is +X."""
    s, c, w, h, t = (b['shoulder_half_m'], b['chest_half_m'], b['waist_half_m'], b['hip_half_m'], b['thigh_radius_m'])
    p = {'pelvis': ((0, 0, 0.94), (h * 0.92, 0.10)), 'waist': ((0, 0, 1.08), (w, 0.085)),
         'chest': ((0, -0.005, 1.25), (c, 0.105)), 'neck': ((0, 0, 1.41), (0.05, 0.05)),
         'head': ((0, -0.01, 1.47), (0.06, 0.065)), 'head_top': ((0, -0.01, 1.62), (0.085, 0.095))}
    for side, x in (('L', 1), ('R', -1)):
        p.update({f'shoulder.{side}': ((x * s, 0, 1.37), (0.048, 0.048)),
                  f'elbow.{side}': ((x * (s + 0.06), 0.01, 1.11), (0.037, 0.037)),
                  f'wrist.{side}': ((x * (s + 0.11), 0, 0.88), (0.028, 0.022)),
                  f'hand.{side}': ((x * (s + 0.125), -0.005, 0.80), (0.03, 0.014)),
                  f'hip.{side}': ((x * h * 0.55, 0, 0.90), (t, t)),
                  f'knee.{side}': ((x * h * 0.55, 0, 0.49), (t * 0.62, t * 0.62)),
                  f'ankle.{side}': ((x * h * 0.55, 0.01, 0.08), (0.036, 0.036)),
                  f'toe.{side}': ((x * h * 0.57, -0.13, 0.025), (0.035, 0.028))})
    return p


EDGES = [('pelvis', 'waist'), ('waist', 'chest'), ('chest', 'neck'), ('neck', 'head'), ('head', 'head_top')] + [
    e for side in 'LR' for e in [('chest', f'shoulder.{side}'), (f'shoulder.{side}', f'elbow.{side}'),
                                 (f'elbow.{side}', f'wrist.{side}'), (f'wrist.{side}', f'hand.{side}'),
                                 ('pelvis', f'hip.{side}'), (f'hip.{side}', f'knee.{side}'),
                                 (f'knee.{side}', f'ankle.{side}'), (f'ankle.{side}', f'toe.{side}')]]

# bone: (head joint, tail joint, parent)
BONES = {'hips': ('pelvis', 'waist', None), 'spine': ('waist', 'chest', 'hips'), 'chest': ('chest', 'neck', 'spine'),
         'neck': ('neck', 'head', 'chest'), 'head': ('head', 'head_top', 'neck')}
for _s in 'LR':
    BONES.update({f'clavicle.{_s}': ('chest', f'shoulder.{_s}', 'chest'),
                  f'upper_arm.{_s}': (f'shoulder.{_s}', f'elbow.{_s}', f'clavicle.{_s}'),
                  f'forearm.{_s}': (f'elbow.{_s}', f'wrist.{_s}', f'upper_arm.{_s}'),
                  f'hand.{_s}': (f'wrist.{_s}', f'hand.{_s}', f'forearm.{_s}'),
                  f'thigh.{_s}': (f'hip.{_s}', f'knee.{_s}', 'hips'),
                  f'shin.{_s}': (f'knee.{_s}', f'ankle.{_s}', f'thigh.{_s}'),
                  f'foot.{_s}': (f'ankle.{_s}', f'toe.{_s}', f'shin.{_s}')})

# Rotations in armature space (axis, degrees), relative to the parent's posed frame.
# +Y rotation swings a downward limb toward -X; -X rotation swings it forward (-Y).
POSE_ROT = {
    'a_pose': {},
    'hand_on_hip': {'upper_arm.L': [('Y', -38), ('X', 12)], 'forearm.L': [('Y', 115)],
                    'upper_arm.R': [('Y', 4)], 'thigh.R': [('Y', 4)], 'thigh.L': [('Y', -2)]},
    'walk': {'thigh.L': [('X', -24)], 'shin.L': [('X', 12)], 'thigh.R': [('X', 18)], 'shin.R': [('X', 22)],
             'foot.R': [('X', -15)], 'upper_arm.L': [('X', 18)], 'upper_arm.R': [('X', -20)],
             'forearm.R': [('X', -15)]},
    'wave': {'upper_arm.R': [('Y', 125)], 'forearm.R': [('Y', 35), ('X', -10)], 'hand.R': [('Y', 10)],
             'upper_arm.L': [('Y', 4)], 'head': [('Y', -6)]},
}


def material(name, color, image=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = 0.75
    if image:
        tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(image))
        mat.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def activate(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def build_body(joints):
    names = list(joints)
    mesh = bpy.data.meshes.new('avatar_body')
    mesh.from_pydata([joints[n][0] for n in names], [(names.index(a), names.index(b)) for a, b in EDGES], [])
    body = bpy.data.objects.new('avatar_body', mesh)
    bpy.context.collection.objects.link(body)
    activate(body)
    body.modifiers.new('Skin', 'SKIN')
    for i, n in enumerate(names):
        body.data.skin_vertices[0].data[i].radius = joints[n][1]
        body.data.skin_vertices[0].data[i].use_root = n == 'pelvis'
    subsurf = body.modifiers.new('Smooth', 'SUBSURF')
    subsurf.levels = subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier='Skin')
    bpy.ops.object.modifier_apply(modifier='Smooth')
    bpy.ops.object.shade_smooth()
    return body


def build_rig(joints):
    arm = bpy.data.armatures.new('avatar_rig')
    rig = bpy.data.objects.new('avatar_rig', arm)
    bpy.context.collection.objects.link(rig)
    activate(rig)
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (head, tail, parent) in BONES.items():
        bone = arm.edit_bones.new(name)
        bone.head, bone.tail = Vector(joints[head][0]), Vector(joints[tail][0])
        if parent:
            bone.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def cut_garment(body, name, keep, offset, mat):
    garment = body.copy()
    garment.data = body.data.copy()
    garment.name = garment.data.name = name
    bpy.context.collection.objects.link(garment)
    groups = {g.index: g.name for g in body.vertex_groups}
    bm = bmesh.new()
    bm.from_mesh(garment.data)
    deform = bm.verts.layers.deform.active
    drop = [v for v in bm.verts if not keep(v.co, {groups[k]: w for k, w in v[deform].items()})]
    bmesh.ops.delete(bm, geom=drop, context='VERTS')
    for v in bm.verts:
        v.co += v.normal * offset
    bm.to_mesh(garment.data)
    bm.free()
    garment.data.materials.clear()
    garment.data.materials.append(mat)
    return garment


def front_back_uv(obj):
    """Left half of the atlas maps the front (-Y facing), right half the back, by orthographic projection."""
    mesh = obj.data
    xs, zs = [v.co.x for v in mesh.vertices], [v.co.z for v in mesh.vertices]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    uv = mesh.uv_layers.new(name='atlas')
    for poly in mesh.polygons:
        back = poly.normal.y > 0
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            u = (co.x - x0) / (x1 - x0)
            uv.data[li].uv = ((1 - u) * 0.5 + 0.5 if back else u * 0.5, (co.z - z0) / (z1 - z0))


def set_pose(rig, pose):
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Quaternion()
    for name, rotations in POSE_ROT[pose].items():
        pb = rig.pose.bones[name]
        rest = pb.bone.matrix_local.to_quaternion()
        q = Quaternion()
        for axis, deg in rotations:
            q = Quaternion(Vector({'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}[axis]), math.radians(deg)) @ q
        pb.rotation_quaternion = rest.inverted() @ q @ rest


def keyframe_poses(rig):
    scene = bpy.context.scene
    for i, pose in enumerate(POSES):
        set_pose(rig, pose)
        for pb in rig.pose.bones:
            for frame in (i * HOLD, (i + 1) * HOLD - 1):
                pb.keyframe_insert('rotation_quaternion', frame=frame)
    scene.frame_start, scene.frame_end, scene.render.fps = 0, len(POSES) * HOLD - 1, 24


def setup_render(scene, height):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 12
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 2
    scene.render.resolution_x, scene.render.resolution_y = 512, 768
    scene.render.film_transparent = True
    bpy.ops.object.camera_add(location=(0, -5, height * 0.52), rotation=(math.radians(90), 0, 0))
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = height * 1.25
    bpy.ops.object.light_add(type='AREA', location=(1.2, -3, 3.2))
    bpy.context.object.data.energy, bpy.context.object.data.size = 500, 4
    bpy.ops.object.light_add(type='AREA', location=(-2, -2, 1.5))
    bpy.context.object.data.energy, bpy.context.object.data.size = 150, 3


def synthetic_atlas(path):
    """Neutral F/B markers keep orientation visible when the viewer tints a garment."""
    size = 128
    img = bpy.data.images.new('synthetic_front_back', width=size, height=size)
    pixels = []
    for y in range(size):
        for x in range(size):
            u = x % (size // 2)
            front = x < size // 2
            ink = (12 <= u < 17 and 30 <= y < 98) or (12 <= u < 46 and 92 <= y < 98)
            ink = ink or (12 <= u < 40 and 63 <= y < 69)
            if not front:
                ink = ink or (40 <= u < 46 and 30 <= y < 98) or (12 <= u < 46 and 30 <= y < 36)
            shade = 0.15 if ink else (0.9 if ((x // 8 + y // 8) % 2) else 1.0)
            pixels.extend((shade, shade, shade, 1))
    img.pixels = pixels
    img.filepath_raw, img.file_format = str(path), 'PNG'
    img.save()
    return path


def validate_body(body_params):
    if not isinstance(body_params, dict) or body_params.keys() - DEFAULT_BODY.keys():
        raise ValueError('body parameters must be an object with known measurement keys')
    b = {**DEFAULT_BODY, **body_params}
    for name, value in b.items():
        limits = (1.3, 2.1) if name == 'height_m' else (0.03, 0.35)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not limits[0] <= value <= limits[1]:
            raise ValueError(f'{name} must be finite and within {limits[0]}-{limits[1]} m')
    return b


def build(output, body_params, top_texture, bottom_texture):
    started = time.perf_counter()
    b = validate_body(body_params)
    output.mkdir(parents=True, exist_ok=True)
    top_texture = top_texture or synthetic_atlas(output / 'synthetic_atlas.png')
    bottom_texture = bottom_texture or top_texture
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    joints = skeleton(b)
    body = build_body(joints)
    body.data.materials.append(material('body', (0.80, 0.62, 0.52)))
    rig = build_rig(joints)
    activate(body)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    if not body.vertex_groups:
        raise RuntimeError('Automatic weights failed: body has no vertex groups')

    elbow_z, shoulder_z = joints['elbow.L'][0][2], joints['shoulder.L'][0][2]
    sleeve_z = elbow_z + 0.45 * (shoulder_z - elbow_z)
    w = lambda g, *names: sum(g.get(n, 0) for n in names)

    def top_keep(co, g):
        if w(g, 'head', 'neck') > 0.35 or co.z > joints['neck'][0][2] - 0.005 or co.z < joints['waist'][0][2] - 0.07:
            return False
        arm = w(g, 'upper_arm.L', 'upper_arm.R', 'forearm.L', 'forearm.R', 'hand.L', 'hand.R')
        return arm < 0.5 or (w(g, 'forearm.L', 'forearm.R', 'hand.L', 'hand.R') < 0.15 and co.z > sleeve_z)

    def bottom_keep(co, g):
        return (co.z < joints['pelvis'][0][2] + 0.08 and co.z > joints['ankle.L'][0][2] + 0.05
                and w(g, 'foot.L', 'foot.R') < 0.3
                and w(g, 'upper_arm.L', 'upper_arm.R', 'forearm.L', 'forearm.R', 'hand.L', 'hand.R') < 0.2)

    top = cut_garment(body, 'garment_top', top_keep, 0.012,
                      material('top', (0.45, 0.07, 0.12), top_texture))
    bottom = cut_garment(body, 'garment_bottom', bottom_keep, 0.010,
                         material('bottom', (0.12, 0.20, 0.38), bottom_texture))
    for g in (top, bottom):
        front_back_uv(g)
        g.parent = rig
    keyframe_poses(rig)

    scene = bpy.context.scene
    setup_render(scene, b['height_m'])
    meshes = [body, top, bottom]
    for i, pose in enumerate(POSES):
        scene.frame_set(i * HOLD)
        scene.render.filepath = str(output / f'pose_{pose}.png')
        bpy.ops.render.render(write_still=True)
    scene.frame_set(0)

    # Scale the reference figure to the requested height at export time only.
    rig.scale = (b['height_m'] / 1.68,) * 3
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes + [rig]:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(output / 'avatar_rigged.glb'), export_format='GLB', use_selection=True,
                              export_animations=True, export_cameras=False, export_lights=False)
    bpy.ops.wm.usd_export(filepath=str(output / 'avatar_rigged.usdz'), selected_objects_only=True,
                          export_animation=True, export_armatures=True, export_materials=True,
                          export_lights=False, export_cameras=False, convert_world_material=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / 'avatar_rigged.blend'))
    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes}
    report = {'generic_base': True, 'personalized': False, 'rigged': True, 'cloth_simulated': False,
              'blender': bpy.app.version_string, 'bones': len(rig.data.bones), 'poses': POSES,
              'triangles': tris, 'triangles_total': sum(tris.values()),
              'glb_bytes': (output / 'avatar_rigged.glb').stat().st_size,
              'usdz_bytes': (output / 'avatar_rigged.usdz').stat().st_size,
              'top_texture': Path(top_texture).name if top_texture else None,
              'elapsed_seconds': round(time.perf_counter() - started, 2), 'body': b,
              'pose_seconds': dict(zip(POSES, range(len(POSES)))),
              'garment_variants': {'garment_top': ['wine', 'blue'],
                                   'garment_bottom': ['blue', 'gray']},
              'variants_note': 'Independent material tints on the same two meshes, no cloth simulation'}
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--body-json', type=Path)
    parser.add_argument('--top-texture', type=Path)
    parser.add_argument('--bottom-texture', type=Path)
    a = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    build(a.output.resolve(), json.loads(a.body_json.read_text()) if a.body_json else {},
          a.top_texture and a.top_texture.resolve(), a.bottom_texture and a.bottom_texture.resolve())
