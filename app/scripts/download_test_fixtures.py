"""Download public test images; no real student photos are included in the ZIP."""
from pathlib import Path
import urllib.request
import cv2
import numpy as np
import argparse
parser=argparse.ArgumentParser();parser.add_argument('directory');args=parser.parse_args();folder=Path(args.directory);folder.mkdir(parents=True,exist_ok=True)
urls={
 'astronaut.png':'https://raw.githubusercontent.com/scikit-image/scikit-image/v0.24.0/skimage/data/astronaut.png',
 'grace_hopper.jpg':'https://raw.githubusercontent.com/matplotlib/matplotlib/main/lib/matplotlib/mpl-data/sample_data/grace_hopper.jpg',
 'right_hands.jpg':'https://storage.googleapis.com/mediapipe-assets/right_hands.jpg',
}
for name,url in urls.items():
    path=folder/name
    if not path.exists():urllib.request.urlretrieve(url,path)
frame=np.zeros((480,640,3),dtype=np.uint8);frame[:,80:560]=cv2.resize(cv2.imread(str(folder/'astronaut.png')),(480,480))
yuv=cv2.cvtColor(frame,cv2.COLOR_BGR2YUV_I420)
(folder/'face.y4m').write_bytes(b'YUV4MPEG2 W640 H480 F30:1 Ip A1:1 C420jpeg\nFRAME\n'+yuv.tobytes())
print(folder.resolve())
