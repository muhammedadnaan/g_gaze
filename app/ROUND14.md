# Round 14 classroom video and Air Pen

This build uses the supplied Round 13 project. The separate Python demo informed the mirrored index-tip mapping and pinch-to-lift behavior. The browser uses the bundled MediaPipe model. No Python camera process is needed.

## Upgrade

Stop the old server and back up the entire installation. Extract into a new folder. Keep your private database, media, licensed face models and environment settings local. Rotate any credentials that were shared. Follow the [upgrade instructions](README.md#upgrade-an-existing-installation-safely). There is no new schema migration. Use Python 3.12 and run `python run.py` from the application folder after installation and migration. Hard-refresh each browser tab.

The built-in LiveKit server is local to one computer. For separate devices, serve the classroom over trusted HTTPS and configure an externally reachable LiveKit server, including WSS, RTC ports and firewall traversal as described in [Round 8](ROUND8.md). The browser uses LIVEKIT_URL. Django uses LIVEKIT_API_URL, LIVEKIT_API_KEY and LIVEKIT_API_SECRET. A tunnel to Django alone cannot carry LiveKit media.

## Controls

Everyone starts in grid view. Speaker view limits the visible participants. Select Show grid to return. Enable sound if the browser blocks autoplay.

Teachers can use the board or grant drawing permission. With the camera on, choose Air pen. Tracking starts without ink. Press D or tap Draw to write with the index tip. Pinch thumb and index to lift, move, and release to start a separate stroke. Use E with extended index and middle fingers to erase. K pauses. A missed detection under 140 ms can preserve a stroke. Large jumps, sustained loss and tool switches start separate strokes. The board batches active ink every 50 ms and keeps shared endpoints. Network delay and camera frame rate still affect latency.

## Validation

- Django ran 83 tests, with 81 passes and two skips for face-model fixtures. System checks, migrations and asset hashes passed.
- All eight Node scripts in scripts/*.mjs passed. Synthetic 1280-pixel horizontal sweeps averaged 5.86, 9.24 and 12.27 pixels of tracking error at 15, 30 and 60 fps. These measure filter lag on simulated input, not physical hand accuracy.
- Three Chromium clients using LiveKit showed all six remote views with advancing frames and nonblack pixels. Tested teacher camera activation after joining, student camera restart, audio, grid switching, drawing permission, revocation and closure. Controlled worker inputs tested drawing and erasing. A moving hand photo sent through the real model produced ink spanning over 120 consecutive columns on each board.
- Chromium produced no direct ICE candidates in this cloud instance. The legacy direct WebRTC mesh test timed out. The separate compatibility test passed JPEG video, PCM audio, microphone access after camera denial and reconnect.
- Physical cameras, different devices, congested networks, real SMTP and biometric accuracy still require local testing.

## Repeat the browser checks

Install the optional Playwright dependency with npm install and set CHROME_PATH to an installed Chromium executable. Stop the launcher before testing. The test runner creates disposable classrooms. Run the following from the folder with manage.py. The moving hand test uses a public TensorFlow.js test photo and FFmpeg.

```bash
curl -fsSL https://raw.githubusercontent.com/tensorflow/tfjs-models/master/hand-pose-detection/test_data/hands.jpg -o /tmp/hands.jpg
ffmpeg -loglevel error -loop 1 -framerate 24 -i /tmp/hands.jpg -vf "crop=354:382:0:0,pad=960:540:303:79:white,crop=640:480:160+120*sin(PI*t):30,format=yuv420p" -t 2 /tmp/hand.y4m
GAZE_TEST_VIDEO=/tmp/hand.y4m GAZE_BROWSER_SCRIPT=hub.cjs python scripts/browser_smoke.py
GAZE_RELAY_ONLY=1 python scripts/browser_smoke.py
```
