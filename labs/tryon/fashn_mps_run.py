"""Full FASHN VTON 1.5 pipeline on a Mac: DWPose (ONNX CPU), parser, MMDiT on MPS.

Times each stage and records peak memory. Uses the repo's public example images
unless --person/--garment are given; output stays in ignored labs/tryon/output.

source labs/tryon/ssd_env.sh
$MODELS_PY labs/tryon/fashn_mps_run.py --dtype float16 --steps 30
"""
import argparse
import json
import resource
import time
from pathlib import Path

import torch
from PIL import Image
from fashn_vton import TryOnPipeline, tryon_mmdit

import mps_probe

tryon_mmdit.rope = mps_probe.rope_cpu64  # MPS has no float64 (see mps_probe.py)
LAB = Path(__file__).resolve().parent


def timed(obj, name, log):
    fn = getattr(obj, name)

    def wrapper(*args, **kwargs):
        t = time.perf_counter()
        out = fn(*args, **kwargs)
        if torch.backends.mps.is_available():
            torch.mps.synchronize()
        log.setdefault(name, []).append(round(time.perf_counter() - t, 2))
        return out
    setattr(obj, name, wrapper)


if __name__ == '__main__':
    import os
    root = Path(os.environ['AIFIT_LAB_ROOT'])
    p = argparse.ArgumentParser()
    p.add_argument('--person', default=root / 'src/fashn/examples/data/model.webp')
    p.add_argument('--garment', default=root / 'src/fashn/examples/data/garment.webp')
    p.add_argument('--category', default='tops', choices=['tops', 'bottoms', 'one-pieces'])
    p.add_argument('--dtype', default='float16', choices=['float32', 'float16', 'bfloat16'])
    p.add_argument('--steps', type=int, default=30)
    p.add_argument('--runs', type=int, default=1, help='>1 gives warm latency')
    p.add_argument('--out', type=Path, default=root / 'output/fashn')
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    log = {}
    t = time.perf_counter()
    pipe = TryOnPipeline(weights_dir=str(root / 'weights'), device='mps')
    pipe.inference_dtype = getattr(torch, a.dtype)
    pipe.tryon_model.to(dtype=pipe.inference_dtype)
    log['load_s'] = round(time.perf_counter() - t, 2)
    timed(pipe, 'pose_model', log)
    timed(pipe.hp_model, 'predict', log)
    timed(pipe, '_sample', log)
    person, garment = Image.open(a.person).convert('RGB'), Image.open(a.garment).convert('RGB')
    totals = []
    for i in range(a.runs):
        t = time.perf_counter()
        result = pipe(person, garment, category=a.category, num_timesteps=a.steps)
        totals.append(round(time.perf_counter() - t, 2))
        result.images[0].save(a.out / f'result_{a.dtype}_{a.steps}steps_{i}.png')
    report = {'dtype': a.dtype, 'steps': a.steps, 'input_shape': list(pipe.tryon_model.input_shape),
              'person': Path(a.person).name, 'garment': Path(a.garment).name, 'total_s': totals,
              'stages_s': log, 'mps_driver_peak_gib': round(torch.mps.driver_allocated_memory() / 2**30, 2),
              'process_max_rss_gib': round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30, 2),
              'torch': torch.__version__, 'onnx_provider': 'CPUExecutionProvider', 'parser_device': 'cpu'}
    (a.out / f'report_{a.dtype}_{a.steps}steps.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
