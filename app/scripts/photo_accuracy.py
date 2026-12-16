"""Run with the two framed public test portraits, never student records."""
from pathlib import Path
import os
import sys
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from classroom.face_demo import embedding, compare
from classroom.hold import observe

folder = Path(os.environ['GAZE_VISION_FIXTURES'])
image = cv2.imread(str(folder/'astronaut.png'))
other = cv2.imread(str(folder/'grace_hopper.jpg'))
ref = embedding(image)
state = {}
for name, frame in [
    ('dimmer', cv2.convertScaleAbs(image, alpha=.75)),
    ('brighter', cv2.convertScaleAbs(image, alpha=1.1, beta=8)),
    ('jpeg', cv2.imdecode(cv2.imencode('.jpg',image,[cv2.IMWRITE_JPEG_QUALITY,65])[1],1)),
    ('480 square', cv2.resize(image,(480,480))),
    ('different', other),
]:
    vector, motion = embedding(frame, signals=True)
    result = compare(ref, vector, .55)
    print(name,result['status'],result['score'])
    assert (result['status']=='MATCH') == (name!='different')
    if name!='different':
        state = observe(state,motion)
        assert not state.get('evidence'), 'Still photo variations triggered motion'
