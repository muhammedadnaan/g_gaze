# Bundled vision assets

The project includes local copies so classroom features do not need to fetch models from a third-party CDN at runtime.

| Asset | Source | License |
| --- | --- | --- |
| MediaPipe Tasks Vision 0.10.22-rc.20250304 JS/WASM | https://www.npmjs.com/package/@mediapipe/tasks-vision | Apache 2.0, `static/vendor/mediapipe/LICENSE` |
| MediaPipe Hand Landmarker float16 model, version 1 | https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task | Apache 2.0, same MediaPipe license |

Google's MediaPipe project and the OpenCV Zoo contributors retain their respective copyrights. SHA-256 checksums of packaged runtime assets are in `ASSET_CHECKSUMS.json`.

Optional tests download the NASA astronaut (Eileen Collins) photograph from scikit-image, the US Navy Grace Hopper photograph from Matplotlib, and the MediaPipe right-hands test image from Google's test assets. These test images are not bundled with the application or copied into a real user's database. The fixture downloader records the exact source URLs.

For the separately supplied InsightFace weights see MODEL_LICENSE.md.

LiveKit browser SDK 2.26.3 from https://www.npmjs.com/package/livekit-client (Apache 2.0). The unmodified ESM distribution and its license are in static/vendor/livekit/. LiveKit Server 1.14.0 runs separately under its upstream license.
