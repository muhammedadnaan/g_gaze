"""Prepare a separate, reproducible face-only fixture folder for Django tests."""
import argparse
from pathlib import Path
import shutil
import cv2

parser = argparse.ArgumentParser()
parser.add_argument('originals', type=Path)
parser.add_argument('destination', type=Path)
args = parser.parse_args()
image = cv2.imread(str(args.originals/'astronaut.png'))
other = args.originals/'grace_hopper.jpg'
if image is None or image.shape[:2] != (512,512) or not other.is_file():
    parser.error('Expected original 512x512 astronaut.png and grace_hopper.jpg')
if args.destination.exists():
    parser.error('Choose a new directory to preserve all existing photos')
args.destination.mkdir(parents=True)
if not cv2.imwrite(str(args.destination/'astronaut.png'),cv2.resize(image[:320,65:385],(512,512))):
    raise OSError('Could not save framed portrait')
shutil.copyfile(other,args.destination/'grace_hopper.jpg')
