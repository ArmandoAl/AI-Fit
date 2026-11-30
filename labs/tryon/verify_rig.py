"""Check the generated rig's actual GLB skin, weights, animation and USDZ package.

This is a transport/structure check, not ARKit conformance or a fit benchmark.
"""
import argparse
import json
import math
import struct
import zipfile
from pathlib import Path

from inspect_glb import inspect


def glb_data(path):
    raw = path.read_bytes()
    inspect(path)
    size = struct.unpack_from('<I', raw, 12)[0]
    spec = json.loads(raw[20:20 + size])
    offset = 20 + size
    length, kind = struct.unpack_from('<II', raw, offset)
    if kind != 0x004E4942 or offset + 8 + length != len(raw):
        raise ValueError('Missing or truncated GLB binary chunk')
    return spec, raw[offset + 8:]


def accessor_rows(spec, binary, index):
    a = spec['accessors'][index]
    if 'sparse' in a:
        raise ValueError('Sparse accessors are not expected in this rig')
    components = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
    fmt = {5121: 'B', 5123: 'H', 5125: 'I', 5126: 'f'}[a['componentType']]
    view = spec['bufferViews'][a['bufferView']]
    row_size = struct.calcsize('<' + fmt * components)
    stride = view.get('byteStride', row_size)
    offset = view.get('byteOffset', 0) + a.get('byteOffset', 0)
    if stride < row_size or offset + (a['count'] - 1) * stride + row_size > len(binary):
        raise ValueError('Accessor exceeds binary buffer')
    rows = [struct.unpack_from('<' + fmt * components, binary, offset + i * stride) for i in range(a['count'])]
    if a.get('normalized'):
        maximum = {5121: 255, 5123: 65535}[a['componentType']]
        rows = [tuple(v / maximum for v in row) for row in rows]
    return rows


def verify(path):
    glb = path / 'avatar_rigged.glb'
    info = inspect(glb)
    assert info['within_initial_budget'], 'GLB exceeds budget or has external resources'
    spec, binary = glb_data(glb)
    names = {n.get('name'): n for n in spec['nodes']}
    meshes = [names[n] for n in ('avatar_body', 'garment_top', 'garment_bottom')]
    assert len({n['mesh'] for n in meshes}) == 3, 'Body and garments must be independent meshes'
    assert len({n['skin'] for n in meshes}) == 1, 'Garments must share the body skin'
    skin = spec['skins'][meshes[0]['skin']]
    assert len(skin['joints']) == 19, 'Expected 19 skeleton joints'
    weighted_vertices = 0
    for node in meshes:
        for primitive in spec['meshes'][node['mesh']]['primitives']:
            attrs = primitive['attributes']
            positions = accessor_rows(spec, binary, attrs['POSITION'])
            weights = accessor_rows(spec, binary, attrs['WEIGHTS_0'])
            joints = accessor_rows(spec, binary, attrs['JOINTS_0'])
            assert len(positions) == len(weights) == len(joints) > 0
            for position, w, j in zip(positions, weights, joints):
                assert all(math.isfinite(v) for v in position), 'Non-finite geometry'
                assert all(math.isfinite(v) and v >= 0 for v in w) and abs(sum(w) - 1) < 0.002, 'Unweighted or invalid vertex'
                assert all(0 <= v < len(skin['joints']) for v in j), 'Invalid joint index'
            weighted_vertices += len(weights)
            material = spec['materials'][primitive['material']]['pbrMetallicRoughness']
            if node is not meshes[0]:
                assert 'TEXCOORD_0' in attrs and 'baseColorTexture' in material, 'Garment atlas was lost'
    assert spec.get('animations'), 'Missing pose animation'
    animated_joints = set()
    changes = 0
    for animation in spec['animations']:
        for channel in animation['channels']:
            sampler = animation['samplers'][channel['sampler']]
            times = [r[0] for r in accessor_rows(spec, binary, sampler['input'])]
            assert times and min(times) == 0 and max(times) >= 3, 'Pose animation must start at zero and cover four poses'
            if channel['target']['node'] in skin['joints']:
                animated_joints.add(channel['target']['node'])
                rows = accessor_rows(spec, binary, sampler['output'])
                changes += any(any(abs(a - b) > 0.01 for a, b in zip(rows[0], r)) for r in rows[1:])
    assert len(animated_joints) == 19 and changes >= 4, 'Export lost joint poses'
    usdz = path / 'avatar_rigged.usdz'
    assert 0 < usdz.stat().st_size <= 20 * 2**20, 'USDZ exceeds budget'
    with zipfile.ZipFile(usdz) as archive:
        entries = archive.infolist()
        assert entries and entries[0].filename.endswith(('.usdc', '.usd', '.usda')), 'USDZ missing root layer'
        assert all(not Path(e.filename).is_absolute() and '..' not in Path(e.filename).parts for e in entries), 'Unsafe package paths'
        assert all(e.compress_type == zipfile.ZIP_STORED for e in entries), 'USDZ entries must be uncompressed'
        assert archive.testzip() is None, 'Corrupt USDZ entry'
        assert any(e.filename.lower().endswith('.png') for e in entries), 'USDZ lost embedded garment atlas'
    return {**info, 'weighted_vertices': weighted_vertices, 'animated_joints': len(animated_joints), 'usdz_bytes': usdz.stat().st_size}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    result = verify(parser.parse_args().output)
    print(json.dumps(result, indent=2))
    print('RIG VERIFIED')
