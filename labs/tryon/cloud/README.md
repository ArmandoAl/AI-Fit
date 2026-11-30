# FASHN on Modal: validation and activation handoff

`modal_fashn.py` remains a preparation script. No deployment, GPU inference or paid
build was run for this change. The complete pipeline's component licenses still need
review before distribution/commercial use; do not infer an end-to-end Apache license
from the main model alone.

`validation.py` is independent of Modal/Torch. It caps streamed request bytes before
JSON parsing, strictly decodes base64, limits image bytes and pixel/dimension counts
before Pillow conversion, rejects animation and accepts JPEG/PNG/WebP only. The
pipeline receives validated category, integer steps/seed and photo type.

Run its synthetic tests using the existing laboratory Python environment:

```sh
labs/tryon/.venv/bin/python -m unittest discover -s labs/tryon/cloud -p 'test_*.py' -v
```

The prepared image pins FASHN code and model revisions from `labs/tryon/RESULTS.md`.
The pinned PyPI versions were checked for public Linux/universal wheels and Python
version metadata; this is not a dependency solver/build or CUDA compatibility test.
The metadata report is generated outside Git at `labs/tryon/output/cloud/dependency_metadata.json`.

After account activation, authorized budget and component-license review, use a
Python environment with Modal/FastAPI/Pillow and authenticate on the deployment host.
The following **later** commands can incur cost and have not been run:

```sh
modal setup
modal run labs/tryon/cloud/modal_fashn.py --person /path/to/public-person.webp --garment /path/to/public-garment.webp --category tops --runs 2 --out /path/to/cloud-results
modal deploy labs/tryon/cloud/modal_fashn.py
```

Use public/synthetic examples for the first trial. The entrypoint's defaults are old
Mac SSD paths; always provide explicit paths on Linux. Record image build, model load,
cold/warm inference, time billed and total cost rather than reusing old estimates.
One L4 container and a 120-second scaledown window cap concurrency, not expenditure.

The Edge integration and server secret names are in
`supabase/functions/tryon-hybrid/README.md`. Configure those only after the protected
Modal endpoint has been validated with valid/invalid proxy auth. The client never gets
the Modal key/secret. Personal photo upload requires separate confirmation.
