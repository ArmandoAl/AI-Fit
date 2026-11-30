"""Bounded, model-independent image/request validation (no GPU or Modal import)."""
import base64
import binascii
import io
import json
from PIL import Image, ImageOps

MAX_BYTES = 15 * 2**20
MAX_SIDE = 2048
MAX_PIXELS = 16_777_216
MAX_BODY = 2 * ((MAX_BYTES + 2) // 3 * 4) + 4096


def decode_base64(value):
    if not isinstance(value, str) or not value or len(value) > (MAX_BYTES + 2) // 3 * 4:
        raise ValueError('invalid image encoding or size')
    try:
        result = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError('invalid image encoding') from None
    if not result or len(result) > MAX_BYTES:
        raise ValueError('image larger than 15 MiB or empty')
    return result


def decode_image(data):
    if not isinstance(data, bytes) or not data or len(data) > MAX_BYTES:
        raise ValueError('image larger than 15 MiB or empty')
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in ('JPEG', 'PNG', 'WEBP'):
                raise ValueError('unsupported image format')
            if source.width * source.height > MAX_PIXELS or max(source.size) > 8192:
                raise ValueError('image dimensions too large')
            if getattr(source, 'n_frames', 1) != 1:
                raise ValueError('animated images are unsupported')
            img = ImageOps.exif_transpose(source).convert('RGB')
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            return img
    except (OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError('invalid image') from None


def validate_body(raw):
    if len(raw) > MAX_BODY:
        raise ValueError('request too large')
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise ValueError('invalid JSON') from None
    if not isinstance(body, dict) or set(body) - {'person_b64', 'garment_b64', 'category', 'steps', 'seed', 'garment_photo_type'}:
        raise ValueError('invalid request fields')
    steps, seed = body.get('steps', 30), body.get('seed', 42)
    if type(steps) is not int or not 10 <= steps <= 50 or type(seed) is not int or not 0 <= seed < 2**31:
        raise ValueError('invalid steps or seed')
    category = body.get('category')
    photo_type = body.get('garment_photo_type', 'model')
    if category not in ('tops', 'bottoms', 'one-pieces') or photo_type not in ('model', 'flat-lay'):
        raise ValueError('invalid category or garment_photo_type')
    return (decode_base64(body.get('person_b64')), decode_base64(body.get('garment_b64')),
            category, steps, seed, photo_type)
