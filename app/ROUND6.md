# Round 6 — Drawing, classroom media and face checks

This cumulative update uses the Round 5 database schema. Preserve local credentials, media, model files, database and environment. Restart the server after replacing application files and hard-refresh all participants.

## Changes

16. **Air drawing.** The preview dot and board cursor now follow the same filtered position. The filter catches up faster during deliberate movement. Stale worker results are discarded after 200 ms or a tool change. A gap over 200 ms starts a new segment. A slow device may show gaps instead of connecting unrelated strokes. The overlay reuses its canvas. Tracking remains manual.
17. **Media.** A completed ICE search with no candidates can request compatibility mode before the 16-second watchdog. The relay encodes one JPEG at a time asynchronously, avoids duplicate video timestamps, and skips frames under network backpressure. It caps queued audio rather than scheduling overlapping speech and cancels queued playback when stopped. Each media packet still requires current classroom authorization. The server checks membership and class state together and skips self-delivery.
18. **Face checks.** During verification, capture requests at least a 480p target even when the outgoing video target is smaller. WebRTC scales outgoing frames separately. Capture is best effort. Camera sampling uses asynchronous JPEG encoding, skips repeated timestamps, respects the server cooldown and times out stalled requests. Two consistent initial poses reduce spurious motion from a noisy first frame. Reopening after more than one second or lost landmarks no longer counts as a blink. The five-second rule, 0.55 threshold, silent operation and teacher review remain.

## Cloud evidence

- A synthetic horizontal sweep covered 70% of a 1280-pixel board in one second. Mean absolute horizontal error in pixels fell from 47.07 to 11.39 at 15 fps, 48.45 to 16.63 at 30 fps and 49.13 to 20.66 at 60 fps. These isolate filter lag. They exclude camera capture, pose estimation, rendering and network time.
- Chromium automated clients used fake devices. The drawing test uses worker inference and injects controlled coordinates for draw and erase. An initial software graphics run stalled. The focused rerun disabled GPU acceleration.
- Direct WebRTC timed out in this cloud. An independent Chromium ICE probe gathered zero candidates. The three-client compatibility run received 16 and 17 image loads across two remote feeds and scheduled 58 audio chunks over three seconds after reconnect. Playback scheduling does not measure audible quality. Favicon 404s and denied requests around class ending appeared in browser logs.
- With buffalo_l on CPU, four variants of one framed public portrait matched (cosine 0.99217–0.99821). Another portrait scored -0.00324. The altered still sequence did not establish motion. Scores are not probabilities. These fixtures cannot validate accuracy for a student population or prove replay resistance.

## Repeat the checks

Use the licensed research environment and an isolated database. Set GAZE_VISION_FIXTURES to a directory with the framed astronaut.png and grace_hopper.jpg described in the capsule. Set CHROME_PATH to the installed Chromium executable. Run the browser checks without the photo variable so they use simulated devices.

```bash
python manage.py test classroom
python scripts/photo_accuracy.py
node scripts/gesture_alpha.mjs
node scripts/quality.mjs
node scripts/accuracy.mjs
unset GAZE_VISION_FIXTURES
GAZE_BROWSER_SCRIPT=round1.cjs python scripts/browser_smoke.py
GAZE_BROWSER_SCRIPT=round2.cjs python scripts/browser_smoke.py
GAZE_RELAY_ONLY=1 python scripts/browser_smoke.py
python scripts/browser_smoke.py
```

The last command requires a working WebRTC path. For acceptance use two physical devices on separate networks. Record mode, actual resolution, frame rate, delay and audio dropouts with hand tracking on and off. Check direction, small lettering, corners, pauses and permission revocation. Evaluate recognition with independent consenting participants in varied light and glasses. Record false matches, false rejections and pending cases separately. Review technical absences before grading.
