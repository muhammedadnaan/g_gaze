"""Reusable image/embedding component; no Django or camera transport dependency."""
import io
import os
import threading
import warnings
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
class UnusableFace(ValueError):
    pass
class ModelUnavailable(RuntimeError):
    pass

_model = None
_lock = threading.Lock()

def decode_image(upload):
    if upload is None or upload.size == 0 or upload.size > MAX_BYTES:
        raise UnusableFace("Upload a JPEG or PNG no larger than 5 MB.")
    if upload.content_type not in ("image/jpeg", "image/png"):
        raise UnusableFace("Only JPEG and PNG images are supported.")
    try:
        raw = upload.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise UnusableFace("Image exceeds 5 MB.")
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format not in ("JPEG", "PNG") or source.width * source.height > MAX_PIXELS:
                    raise UnusableFace("Use a JPEG or PNG below 16 megapixels.")
                source.verify()
            with Image.open(io.BytesIO(raw)) as source:
                rgb = ImageOps.exif_transpose(source).convert("RGB")
                rgb.thumbnail((1600,1600))
                return cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2BGR)
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise UnusableFace("The image cannot be read safely. Choose another JPEG or PNG.") from exc

def _load():
    global _model
    if _model is None:
        if os.environ.get("INSIGHTFACE_LICENSE_ACCEPTED") != "1":
            raise ModelUnavailable("Read MODEL_LICENSE.md and set INSIGHTFACE_LICENSE_ACCEPTED=1 for permitted use.")
        root = Path(os.environ.get("INSIGHTFACE_ROOT", str(Path.home()/".insightface"))).expanduser()
        folder = root / "models" / "buffalo_l"
        if not all((folder / name).is_file() for name in ("det_10g.onnx", "w600k_r50.onnx")):
            raise ModelUnavailable("Model files are missing. Follow README.md to install buffalo_l before starting.")
        try:
            from insightface.app import FaceAnalysis
            model = FaceAnalysis(name="buffalo_l", root=str(root), allowed_modules=["detection","recognition","landmark_2d_106"], providers=["CPUExecutionProvider"])
            model.prepare(ctx_id=-1, det_size=(640,640), det_thresh=0.5)
            _model = model
        except Exception as exc:
            raise ModelUnavailable("Model could not load. Check the dependencies and buffalo_l files.") from exc
    return _model

def normalize(value):
    vector = np.asarray(value, dtype=np.float32)
    norm = np.linalg.norm(vector)
    if vector.shape != (512,) or not np.isfinite(vector).all() or norm < 1e-8:
        raise UnusableFace("The model returned an invalid face embedding.")
    return vector / norm

def embedding(image, signals=False):
    with _lock:  # one model per process, serialized inference and initialization
        faces = _load().get(image)
    if len(faces) != 1:
        raise UnusableFace("No face detected. Face the camera in good light." if not faces else "Multiple faces detected. Only one person should be visible.")
    face = faces[0]
    x1,y1,x2,y2 = np.asarray(face.bbox, dtype=int)
    h,w = image.shape[:2]
    x1,y1,x2,y2 = max(0,x1),max(0,y1),min(w,x2),min(h,y2)
    if min(x2-x1,y2-y1) < 100 or float(face.det_score) < 0.65:
        raise UnusableFace("Face is too small or unclear. Move closer and face forward.")
    crop = cv2.cvtColor(image[y1:y2,x1:x2], cv2.COLOR_BGR2GRAY)
    if cv2.Laplacian(crop, cv2.CV_64F).var() < 35:
        raise UnusableFace("Face looks blurred. Hold still and improve focus.")
    if not 35 <= float(crop.mean()) <= 225:
        raise UnusableFace("Face is too dark or overexposed. Use even front lighting.")
    vector = normalize(face.embedding)
    if not signals:
        return vector
    left, right, nose = face.kps[:3]
    axis = right-left
    relative = nose-(left+right)/2
    norm = max(float(axis @ axis), 1.)
    # Eye-relative nose position ignores whole-frame translation and zoom.
    pose = [float(relative @ axis)/norm,
            float(relative @ np.array([-axis[1],axis[0]]))/norm]
    eyes = None
    pts = face.get('landmark_2d_106')
    if pts is not None:
        def aperture(indices):
            a,b,c,d,e,f = pts[indices]
            length = np.linalg.norm
            return float((length(b-f)+length(c-e))/max(2*length(a-d),1))
        eyes = (aperture([35,41,42,39,37,36])+aperture([89,95,96,93,91,90]))/2
    return vector, pose+[eyes]

def compare(reference, live, threshold):
    score = float(np.clip(np.dot(normalize(reference), normalize(live)), -1, 1))
    return {"status":"MATCH" if score >= threshold else "NO_MATCH", "score":round(score, 5), "threshold":threshold, "experimental":True}
