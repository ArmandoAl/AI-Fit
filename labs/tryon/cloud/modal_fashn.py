"""FASHN VTON 1.5 on Modal: on-demand L4 GPU, scales to zero, no machine running 24/7.

Weights are baked into the image at the revisions measured in RESULTS.md, so a cold start
only loads them from Modal's image cache. One container at most (concurrency cap, not a monetary cap). The web
endpoint requires Modal proxy-auth headers (Modal-Key / Modal-Secret); images are
processed in memory and not stored.

Test once from the Mac (public example images, prints timings, saves the result):
    modal run labs/tryon/cloud/modal_fashn.py
    modal run labs/tryon/cloud/modal_fashn.py --person p.jpg --garment g.jpg --category tops
Deploy the endpoint for the app:
    modal deploy labs/tryon/cloud/modal_fashn.py
"""
import base64
import io
import time
from pathlib import Path

import modal
from fastapi import Request
from validation import MAX_BODY, decode_image, validate_body

FASHN_CODE_REV = '7c0f10af3f91ad4048fe9729c470a13ef905d25a'
WEIGHTS = {  # repo: (revision, files or None for whole snapshot)
    'fashn-ai/fashn-vton-1.5': ('7720683168567eb5a2a4c67f15116c6e29c83ded', ['model.safetensors']),
    'fashn-ai/DWPose': ('548b5df25b84d9f4aac0611dfa1c2a7a12f15571', ['yolox_l.onnx', 'dw-ll_ucoco_384.onnx']),
    'fashn-ai/fashn-human-parser': ('1f80c34dbab321c5730dda5c3fea279fd3e97498', None),
}
WEIGHTS_DIR = '/weights'
MAX_SIDE = 2048
MAX_BYTES = 15 * 2**20


def download_weights():
    from huggingface_hub import hf_hub_download, snapshot_download
    for repo, (rev, files) in WEIGHTS.items():
        if files is None:
            snapshot_download(repo, revision=rev)  # parser: HF cache, found by from_pretrained
            continue
        target = WEIGHTS_DIR + ('/dwpose' if repo.endswith('DWPose') else '')
        for f in files:
            hf_hub_download(repo, f, revision=rev, local_dir=target)


image = (
    modal.Image.debian_slim(python_version='3.12')
    .apt_install('git', 'libgl1', 'libglib2.0-0')
    .pip_install('torch==2.15.0', 'torchvision==0.29.2', 'safetensors==0.8.0', 'huggingface-hub==2.4.0',
                 'numpy==2.3.5', 'opencv-python-headless==5.1.0.95', 'tqdm==4.70.1', 'einops==0.8.2',
                 'onnxruntime==1.32.0', 'matplotlib==3.11.2', 'transformers==5.24.1',
                 'fashn-human-parser==0.1.1', 'pillow==13.0.0', 'fastapi[standard]')
    .run_commands(f'git clone https://github.com/fashn-AI/fashn-vton-1.5.git /opt/fashn && '
                  f'git -C /opt/fashn checkout {FASHN_CODE_REV} && pip install --no-deps -e /opt/fashn')
    .env({'HF_HOME': '/hf', 'HF_HUB_OFFLINE': '0'})
    .run_function(download_weights)
    .env({'HF_HUB_OFFLINE': '1'})
    .add_local_python_source('validation')
)

app = modal.App('aifit-fashn-tryon', image=image)


@app.cls(gpu='L4', max_containers=1, scaledown_window=120, timeout=600)
class TryOn:
    @modal.enter()
    def load(self):
        t = time.perf_counter()
        from fashn_vton import pipeline as fp
        detector = fp.DWposeDetector
        fp.DWposeDetector = lambda checkpoints_dir, device: detector(checkpoints_dir, device='cpu')  # CPU ORT
        self.pipe = fp.TryOnPipeline(weights_dir=WEIGHTS_DIR, device='cuda')
        self.load_s = round(time.perf_counter() - t, 2)

    def _run(self, person: bytes, garment: bytes, category: str, steps: int, seed: int,
             garment_photo_type: str) -> dict:
        if category not in ('tops', 'bottoms', 'one-pieces') or type(steps) is not int or not 10 <= steps <= 50:
            raise ValueError('category must be tops/bottoms/one-pieces and steps 10-50')
        if garment_photo_type not in ('model', 'flat-lay'):
            raise ValueError('garment_photo_type must be model or flat-lay')
        if type(seed) is not int or not 0 <= seed < 2**31:
            raise ValueError('invalid seed')
        import torch
        t = time.perf_counter()
        out = self.pipe(decode_image(person), decode_image(garment), category=category, num_timesteps=steps,
                        seed=seed, garment_photo_type=garment_photo_type).images[0]
        torch.cuda.synchronize()
        buf = io.BytesIO()
        out.save(buf, format='PNG')
        return {'png': buf.getvalue(), 'inference_s': round(time.perf_counter() - t, 2), 'load_s': self.load_s,
                'gpu': torch.cuda.get_device_name(), 'peak_vram_gib': round(torch.cuda.max_memory_allocated() / 2**30, 2),
                'steps': steps, 'dtype': str(self.pipe.inference_dtype).split('.')[-1]}

    @modal.method()
    def run(self, person: bytes, garment: bytes, category: str = 'tops', steps: int = 30, seed: int = 42,
            garment_photo_type: str = 'model') -> dict:
        return self._run(person, garment, category, steps, seed, garment_photo_type)

    @modal.fastapi_endpoint(method='POST', requires_proxy_auth=True)
    async def tryon(self, request: Request) -> dict:
        """Bound raw input before JSON/base64/image decoding, even for chunked requests."""
        from fastapi import HTTPException
        raw = bytearray()
        try:
            async for chunk in request.stream():
                if len(raw) + len(chunk) > MAX_BODY:
                    raise ValueError('request too large')
                raw.extend(chunk)
            args = validate_body(raw)
            # Validate pixels before allocating model tensors.
            decode_image(args[0])
            decode_image(args[1])
            r = self._run(*args)
        except (KeyError, ValueError, OSError):
            raise HTTPException(status_code=400, detail='Invalid try-on request') from None
        r['image_png_b64'] = base64.b64encode(r.pop('png')).decode()
        return r


@app.local_entrypoint()
def main(person: str = '', garment: str = '', category: str = 'tops', steps: int = 30, runs: int = 2,
         out: str = ''):
    import json
    import os
    root = Path(os.environ.get('AIFIT_LAB_ROOT', '/Volumes/AppleSSD/aifit-tryon'))
    person = person or str(root / 'src/fashn/examples/data/model.webp')
    garment = garment or str(root / 'src/fashn/examples/data/garment.webp')
    target = Path(out or root / 'output/cloud')
    target.mkdir(parents=True, exist_ok=True)
    p, g = Path(person).read_bytes(), Path(garment).read_bytes()
    service = TryOn()
    rows = []
    for i in range(runs):  # first call includes the cold start; later ones are warm
        t = time.perf_counter()
        r = service.run.remote(p, g, category, steps)
        r['round_trip_s'] = round(time.perf_counter() - t, 2)
        (target / f'cloud_result_{i}.png').write_bytes(r.pop('png'))
        rows.append(r)
        print(json.dumps(r))
    (target / 'cloud_report.json').write_text(json.dumps(rows, indent=2) + '\n')
