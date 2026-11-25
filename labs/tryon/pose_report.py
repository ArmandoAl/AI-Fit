"""Local DWPose view/pose report for reference photos. Nothing leaves the machine.

Heuristic labels, to be reviewed by a person: 'front' (both eyes), 'profile' (one eye/ear
side only), 'back' (shoulders without face), plus full-body (ankles) and people count.

source labs/tryon/ssd_env.sh
$MODELS_PY labs/tryon/pose_report.py <images_dir> <report.json>
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from fashn_vton.dwpose.wholebody import Wholebody

T = 0.3  # keypoint visibility threshold
BODY = ['nose', 'neck', 'r_shoulder', 'r_elbow', 'r_wrist', 'l_shoulder', 'l_elbow', 'l_wrist', 'r_hip',
        'r_knee', 'r_ankle', 'l_hip', 'l_knee', 'l_ankle', 'r_eye', 'l_eye', 'r_ear', 'l_ear']


def view(v):
    eyes, ears = v['r_eye'] + v['l_eye'], v['r_ear'] + v['l_ear']
    if v['r_shoulder'] and v['l_shoulder'] and not (v['nose'] or eyes):
        return 'back'
    if eyes == 2 and v['nose']:
        return 'front'
    if eyes == 1 or (ears == 1 and v['nose']):
        return 'profile'
    return 'unknown'


def person(cand, score):
    body = cand[:18]
    vis = {n: int(score[i] > T) for i, n in enumerate(BODY)}
    pts = body[score[:18] > T]
    return {'visible_body_points': sum(vis.values()), 'view': view(vis),
            'full_body': bool(vis['r_ankle'] or vis['l_ankle']),
            'hips_visible': bool(vis['r_hip'] and vis['l_hip']),
            'bbox_height_frac': None}, pts


def analyze(model, path):
    img = np.array(ImageOps.exif_transpose(Image.open(path)).convert('RGB'))
    cand, subset = model(img[..., ::-1])
    people = []
    for c, s in zip(cand, subset):
        row, pts = person(c, s)
        if row['visible_body_points'] < 4:
            continue
        row['bbox_height_frac'] = round(float(np.ptp(pts[:, 1]) / img.shape[0]), 2)
        people.append(row)
    people.sort(key=lambda r: -r['bbox_height_frac'])
    return {'image': path.name, 'size': [img.shape[1], img.shape[0]], 'people': len(people),
            'main': people[0] if people else None}


if __name__ == '__main__':
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    model = Wholebody(checkpoints_dir=str(Path(os.environ['AIFIT_LAB_ROOT']) / 'weights/dwpose'), device='cpu')
    rows = [analyze(model, p) for p in sorted(src.glob('*.jpg'))]
    out.write_text(json.dumps(rows, indent=2) + '\n')
    for r in rows:
        m = r['main'] or {}
        print(f"{r['image'][:20]:20} people={r['people']} view={m.get('view')} full_body={m.get('full_body')} "
              f"points={m.get('visible_body_points')} height={m.get('bbox_height_frac')}")
