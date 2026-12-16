"""InsightFace buffalo_l verification of the authenticated student's reference image."""
import base64
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from django.conf import settings


class VisionError(ValueError):
    def __init__(self, code, message):
        self.code, self.message = code, message
        super().__init__(message)


def decode_image(raw):
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.width * image.height > 24_000_000:
                raise VisionError('image_size', 'Image is too large.')
            image = ImageOps.exif_transpose(image).convert('RGB')
            image.thumbnail((1280, 1280))
            return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise VisionError('invalid_image', 'Image could not be read.') from exc


def decode_frame(data):
    if not isinstance(data, str) or len(data) > 1_500_000:
        raise VisionError('invalid_frame', 'Invalid camera frame.')
    try:
        return decode_image(base64.b64decode(data.split(',')[-1], validate=True))
    except (ValueError, TypeError) as exc:
        if isinstance(exc, VisionError):
            raise
        raise VisionError('invalid_frame', 'Invalid camera frame.') from exc


class FaceEngine:
    def feature(self, frame, signals=False):
        from .face_demo import embedding, ModelUnavailable, UnusableFace
        try:
            return embedding(frame, signals=signals)
        except ModelUnavailable as exc:
            raise VisionError('model_unavailable', str(exc)) from exc
        except UnusableFace as exc:
            raise VisionError('unusable_face', str(exc)) from exc


@lru_cache(maxsize=1)
def engine():
    return FaceEngine()


@lru_cache(maxsize=256)
def reference_feature(path, modified_ns, size):
    return engine().feature(decode_image(Path(path).read_bytes()))


def validate_reference(raw):
    engine().feature(decode_image(raw))


def verify_face(frame, session, user):
    profile = user.profile
    if profile.role != 'student' or profile.department != session.subject.department or profile.semester != session.subject.semester or profile.admission_year != session.subject.admission_year:
        raise VisionError('ineligible', 'Student does not belong to this class.')
    if not profile.photo:
        raise VisionError('reference_missing', 'Student reference photo is missing.')
    path = Path(profile.photo.path)
    if not path.is_file():
        raise VisionError('reference_missing', 'Student reference photo file is missing.')
    try:
        stat = path.stat()
        reference = reference_feature(str(path), stat.st_mtime_ns, stat.st_size)
    except VisionError as exc:
        raise VisionError('reference_invalid', 'Reference photo: ' + exc.message) from exc
    live, motion = engine().feature(frame, signals=True)
    from .face_demo import compare
    result = compare(reference, live, settings.FACE_COSINE_THRESHOLD)
    return {'motion':motion, 'matched': result['status'] == 'MATCH', 'similarity': result['score']}
