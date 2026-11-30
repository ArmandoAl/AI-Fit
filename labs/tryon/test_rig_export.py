"""Small negative controls for the exported-rig checks (no Blender required)."""
import json
import os
import subprocess
import struct
import tempfile
import unittest
from pathlib import Path

from verify_rig import accessor_rows, glb_data


class RigExportChecks(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('BLENDER'), 'Set BLENDER to run actual Blender parameter validation')
    def test_bad_measurements_fail_before_export(self):
        code = """import sys, math
sys.path.insert(0, 'labs/tryon')
from rig_avatar import validate_body
assert validate_body({})['height_m'] == 1.68
assert validate_body({'height_m': 1.75})['height_m'] == 1.75
for data in [[], {'unknown': 1}, {'height_m': True}, {'height_m': float('nan')}, {'height_m': 0}, {'shoulder_half_m': 0}, {'waist_half_m': 'wide'}]:
    try:
        validate_body(data)
    except ValueError:
        continue
    raise AssertionError(f'accepted invalid body parameters: {data}')
print('BODY PARAMETERS VERIFIED')
"""
        result = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--threads', '2',
                                 '--python-exit-code', '1', '--python-expr', code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('BODY PARAMETERS VERIFIED', result.stdout)

    @unittest.skipUnless(os.environ.get('BLENDER'), 'Set BLENDER after generating the synthetic rig')
    def test_usdz_roundtrip_preserves_skin_and_animation(self):
        code = """import bpy
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
bpy.ops.wm.usd_import(filepath='labs/tryon/output/avatar/avatar_rigged.usdz')
rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
assert len(rigs) == 1 and len(rigs[0].data.bones) == 19
rig = rigs[0]
assert rig.animation_data and rig.animation_data.action
for name in ['avatar_body', 'garment_top', 'garment_bottom']:
    obj = bpy.data.objects[name]
    assert obj.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in obj.modifiers)
bpy.context.scene.frame_set(0)
rest = {b.name: b.matrix.copy() for b in rig.pose.bones}
bpy.context.scene.frame_set(24)
assert any(abs(rest[b.name][i][j] - b.matrix[i][j]) > 0.01 for b in rig.pose.bones for i in range(4) for j in range(4))
print('USDZ ROUNDTRIP VERIFIED')
"""
        result = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--threads', '2',
                                 '--python-exit-code', '1', '--python-expr', code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('USDZ ROUNDTRIP VERIFIED', result.stdout)

    def test_installer_rejects_unavailable_blender(self):
        script = Path(__file__).resolve().parents[2] / 'scripts' / 'prepare_tryon_assets.sh'
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(['bash', str(script)], env={**os.environ, 'BLENDER': str(Path(directory) / 'missing')},
                                    capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('BLENDER is not executable', result.stderr)

    def test_accessor_honors_stride_and_normalization(self):
        spec = {'accessors': [{'componentType': 5121, 'count': 2, 'type': 'VEC4', 'normalized': True, 'bufferView': 0}],
                'bufferViews': [{'byteOffset': 2, 'byteStride': 6}]}
        rows = accessor_rows(spec, bytes([9, 9, 255, 0, 0, 0, 7, 7, 0, 255, 0, 0]), 0)
        self.assertEqual(rows, [(1, 0, 0, 0), (0, 1, 0, 0)])
        with self.assertRaises(ValueError):
            accessor_rows(spec, bytes([9] * 8), 0)

    def test_glb_rejects_corruption_after_positive_control(self):
        spec = json.dumps({'meshes': [], 'accessors': [], 'buffers': [{'byteLength': 4}]}).encode()
        spec += b' ' * (-len(spec) % 4)
        binary = b'\0' * 4
        raw = struct.pack('<4sII', b'glTF', 2, 28 + len(spec) + len(binary)) + struct.pack('<II', len(spec), 0x4E4F534A) + spec + struct.pack('<II', len(binary), 0x004E4942) + binary
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'test.glb'
            p.write_bytes(raw)
            self.assertEqual(glb_data(p)[1], binary)
            p.write_bytes(raw[:-1])
            with self.assertRaises(ValueError):
                glb_data(p)
            p.write_bytes(raw.replace(b'glTF', b'FAIL', 1))
            with self.assertRaises(ValueError):
                glb_data(p)


if __name__ == '__main__':
    unittest.main()
