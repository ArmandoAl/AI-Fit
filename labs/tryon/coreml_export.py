"""Export ONE conditional MMDiT step of FASHN VTON 1.5 to Core ML and compare with PyTorch.

Only the denoiser. Pose (DWPose), parser (SegFormer), the 30-step Euler/CFG loop and
pre/post-processing are NOT converted, so this is not an iPhone pipeline.

source labs/tryon/ssd_env.sh && $MODELS_PY labs/tryon/coreml_export.py
"""
import json
import os
import time
from pathlib import Path

import coremltools as ct
import numpy as np
import torch
from fashn_vton import tryon_mmdit
from safetensors.torch import load_file

ROOT = Path(os.environ['AIFIT_LAB_ROOT'])
OUT = ROOT / 'output/coreml'


_upstream_prepare = tryon_mmdit.prepare


def prepare_export(img, patch_size=1):
    """Same ids as upstream prepare(), without in-place index_put (unsupported by the converter)."""
    bs, c, h, w = img.shape
    img = img.flatten(2).transpose(1, 2) if patch_size == 1 else _upstream_prepare(img, patch_size)[0]
    hh, ww = torch.meshgrid(torch.arange(h // patch_size), torch.arange(w // patch_size), indexing='ij')
    ids = torch.stack([torch.zeros_like(hh), hh, ww], dim=-1).float().reshape(1, -1, 3).expand(bs, -1, -1)
    return img, ids.to(img.device)


_upstream_rope = tryon_mmdit.rope


# Core ML: no einsum outer product here and tensors must be rank <= 5, so the 2x2 RoPE
# rotation is kept flattened as 4 values [a00, a01, a10, a11] instead of upstream's (..., 2, 2).
_upstream_apply_rope = tryon_mmdit.apply_rope
_upstream_embed_forward = tryon_mmdit.EmbedND.forward


def rope_export(pos, dim, theta):
    scale = torch.arange(0, dim, 2, dtype=torch.float64, device=pos.device) / dim
    out = pos.unsqueeze(-1) * (1.0 / (theta**scale))
    return torch.stack([torch.cos(out), -torch.sin(out), torch.sin(out), torch.cos(out)], dim=-1).float()


def embed_forward_export(self, ids):
    return torch.cat([rope_export(ids[..., i], self.axes_dim[i], self.theta)
                      for i in range(ids.shape[-1])], dim=-2).unsqueeze(1)


def apply_rope_export(xq, xk, f):
    def rotate(x):
        x = x.float().reshape(*x.shape[:-1], -1, 2)
        x0, x1 = x[..., 0], x[..., 1]
        return torch.stack([f[..., 0] * x0 + f[..., 1] * x1, f[..., 2] * x0 + f[..., 3] * x1], dim=-1)
    return rotate(xq).reshape(*xq.shape).type_as(xq), rotate(xk).reshape(*xk.shape).type_as(xk)


def check_export_patches():
    x = torch.rand(2, 5, 6, 4)
    a, b = _upstream_prepare(x), prepare_export(x)
    assert torch.equal(a[0], b[0]) and torch.equal(a[1], b[1]), 'prepare_export diverges from upstream'
    embed = tryon_mmdit.EmbedND(dim=128, theta=10000, axes_dim=[16, 56, 56])
    q, k = torch.randn(2, 10, 24, 128), torch.randn(2, 10, 24, 128)
    up = _upstream_apply_rope(q, k, _upstream_embed_forward(embed, b[1]))
    ex = apply_rope_export(q, k, embed_forward_export(embed, b[1]))
    assert all(torch.allclose(u, e, atol=1e-6) for u, e in zip(up, ex)), 'RoPE export patch diverges'
    tryon_mmdit.prepare, tryon_mmdit.apply_rope = prepare_export, apply_rope_export
    tryon_mmdit.EmbedND.forward = embed_forward_export


class Step(torch.nn.Module):
    """Conditional branch only (mask all true); CFG would run it twice per step."""

    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, x, times, ca_images, garment_images, person_poses, garment_poses, garment_categories):
        return self.model(x, times, ca_images, garment_images, person_poses, garment_poses,
                          garment_categories=garment_categories)['x']


def example():
    g = torch.Generator().manual_seed(0)
    r = lambda c: torch.rand((1, c, 864, 576), generator=g) * 2 - 1
    return (r(3), torch.tensor([0.5]), r(3), r(3), r(1), r(1), torch.tensor([0], dtype=torch.int32))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    check_export_patches()
    report = {'scope': 'single conditional MMDiT step only', 'coremltools': ct.__version__, 'torch': torch.__version__}
    model = tryon_mmdit.TryOnModel()
    model.load_state_dict(load_file(ROOT / 'weights/model.safetensors'))
    step = Step(model).eval()
    args = example()
    with torch.inference_mode():
        t = time.perf_counter()
        reference = step(*args).numpy()
        report['torch_cpu_fp32_s'] = round(time.perf_counter() - t, 2)
    t = time.perf_counter()
    traced = torch.jit.trace(step, args, check_trace=False)
    names = ['x', 'times', 'ca_images', 'garment_images', 'person_poses', 'garment_poses', 'garment_categories']
    inputs = [ct.TensorType(name=n, shape=a.shape, dtype=np.int32 if a.dtype == torch.int32 else np.float32)
              for n, a in zip(names, args)]
    mlmodel = ct.convert(traced, inputs=inputs, outputs=[ct.TensorType(name='velocity')],
                         convert_to='mlprogram', compute_precision=ct.precision.FLOAT16,
                         minimum_deployment_target=ct.target.iOS18)
    report['convert_s'] = round(time.perf_counter() - t, 2)
    package = OUT / 'fashn_mmdit_step_fp16.mlpackage'
    mlmodel.save(str(package))
    report['package_bytes'] = sum(f.stat().st_size for f in package.rglob('*') if f.is_file())
    feed = {n: a.numpy() for n, a in zip(names, args)}
    for units in ('CPU_AND_GPU', 'CPU_AND_NE', 'ALL'):
        try:
            m = ct.models.MLModel(str(package), compute_units=getattr(ct.ComputeUnit, units))
            times_s = []
            for _ in range(2):
                t = time.perf_counter()
                out = m.predict(feed)['velocity']
                times_s.append(round(time.perf_counter() - t, 2))
            d = np.abs(out.astype(np.float32) - reference)
            report[units] = {'predict_s': times_s, 'max_abs': round(float(d.max()), 4),
                             'mean_abs': round(float(d.mean()), 5), 'finite': bool(np.isfinite(out).all())}
        except Exception as error:
            report[units] = {'error': f'{type(error).__name__}: {str(error)[:300]}'}
    report['reference_abs_mean'] = round(float(np.abs(reference).mean()), 4)
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
