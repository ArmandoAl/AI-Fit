"""Probe FASHN VTON 1.5 TryOnModel on Apple MPS before trusting the full pipeline.

Runs one CFG forward step per dtype at the model's fixed 864x576 input and records
op errors, latency and MPS memory. Random weights by default (checks ops and memory
only, output is meaningless); --weights loads model.safetensors.

source labs/tryon/ssd_env.sh && $MODELS_PY labs/tryon/mps_probe.py [--patch-rope] [--weights W]
"""
import argparse
import json
import time
import traceback

import torch
from fashn_vton import tryon_mmdit


def rope_cpu64(pos, dim, theta):
    # MPS has no float64: compute the table on CPU exactly as upstream, then move it.
    return _upstream_rope(pos.cpu(), dim, theta).to(pos.device)


_upstream_rope = tryon_mmdit.rope


def inputs(model, device, dtype):
    h, w = model.input_shape
    g = torch.Generator().manual_seed(0)
    r = lambda c: (torch.rand((1, c, h, w), generator=g) * 2 - 1).to(device, dtype)
    return (r(3), torch.full((1,), 0.5).to(device, dtype)), dict(
        person_poses=r(1), garment_poses=r(1), ca_images=r(3), garment_images=r(3),
        garment_categories=torch.tensor([0], device=device))


def run(state, device, dtype, steps):
    row = {'device': device, 'dtype': str(dtype).split('.')[-1]}
    try:
        torch.manual_seed(0)  # identical random init across devices for comparison
        model = tryon_mmdit.TryOnModel()
        if state is not None:
            model.load_state_dict(state)
        model.to(device, dtype=dtype).eval()
        row['params_m'] = round(sum(p.numel() for p in model.parameters()) / 1e6, 1)
        args, kwargs = inputs(model, device, dtype)
        times = []
        with torch.inference_mode():
            for _ in range(steps):
                t = time.perf_counter()
                out = model.forward_for_cfg(*args, **kwargs)['v_c']
                if device == 'mps':
                    torch.mps.synchronize()
                times.append(round((time.perf_counter() - t) * 1000, 1))
        row.update(ok=True, step_ms=times, finite=bool(torch.isfinite(out.float()).all()),
                   out=out.float().cpu())
        if device == 'mps':
            row['mps_driver_gib'] = round(torch.mps.driver_allocated_memory() / 2**30, 2)
    except Exception as error:  # record the exact op failure, do not hide it
        row.update(ok=False, error=f'{type(error).__name__}: {str(error)[:400]}',
                   where=traceback.extract_tb(error.__traceback__)[-1].line)
    finally:
        model = None
        if device == 'mps':
            torch.mps.empty_cache()
    return row


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--weights')
    p.add_argument('--patch-rope', action='store_true')
    p.add_argument('--steps', type=int, default=2)
    p.add_argument('--dtypes', default='float32,float16,bfloat16')
    p.add_argument('--cpu-reference', action='store_true', help='fp32 CPU run to compare MPS outputs')
    a = p.parse_args()
    if a.patch_rope:
        tryon_mmdit.rope = rope_cpu64
    state = None
    if a.weights:
        from safetensors.torch import load_file
        state = load_file(a.weights)
    rows = [run(state, 'mps', getattr(torch, d), a.steps) for d in a.dtypes.split(',')]
    if a.cpu_reference:
        ref = run(state, 'cpu', torch.float32, 1)
        rows.append(ref)
        for r in rows[:-1]:
            if r.get('ok') and ref.get('ok'):
                d = (r['out'] - ref['out']).abs()
                r['vs_cpu_fp32'] = {'max_abs': round(d.max().item(), 4), 'mean_abs': round(d.mean().item(), 5)}
    for r in rows:
        r.pop('out', None)
    print(json.dumps({'torch': torch.__version__, 'weights': bool(a.weights),
                      'patch_rope': a.patch_rope, 'runs': rows}, indent=2))
