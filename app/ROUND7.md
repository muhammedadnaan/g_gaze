# Round 7 — Air Pen, video delay and attendance

Use the existing database schema. Preserve the local database, media, .env, virtual environment and model weights. Update Django files and browser assets together, restart the server and hard-refresh all participating browsers. A new relay client expects acknowledgements from the updated server.

## Bug 19

A worker could return a frame from before a Draw → Erase → Draw switch. Checking only the final mode allowed that frame to place ink. Each toggle now advances a revision even if the tool returns to its previous value. A frame keeps the revision from before bitmap creation. The client rejects a mismatch, old worker or frame older than 200 ms. The test failed on Round 6 and passes for four rapid transitions, a fresh frame and a late reply after stopping.

## Classroom acceptance

A teacher and two simulated students used separate authenticated Chromium contexts. Individual access opened only the intended student's board. The teacher received pointer strokes and controlled Air Pen drawing and erasing. Individual revocation, grant all, exclusion, revoke all, camera release and manual restart passed. The server tests also checked self-grant rejection and blocked strokes. An initial concurrent run timed out waiting six seconds for the board while the face suite ran. The isolated run passed with the same timeout. Repeat under load before a larger class.

### Compatibility video delay

The browser's socket queue can drain even when the server is behind. The new sender ordinarily permits one outstanding JPEG and three speech packets. It skips extra packets while waiting for acknowledgements and expires lost acknowledgements after 1.2 seconds. Acknowledgement measures server processing, not receipt by a viewer. Under heavy load this trades some frames or speech for lower backlog.

The optional Playwright probe stamps student JPEGs at canvas capture and reads the timestamp at image load on the teacher page. The two clocks share a host. Each interval lasts eight seconds and counts only frames both captured and loaded in that interval. This excludes sensor exposure, display scanout, lost frames and some late arrivals. The test uses simulated media. It does not time direct WebRTC.

| Run | Tracking | Frames | Median | 95th percentile |
|---|---|---:|---:|---:|
| Before acknowledgements | Off | 11 | 1,211 ms | 3,786 ms |
| Before acknowledgements | On | 0 | unavailable | unavailable |
| Updated | Off | 7 | 715 ms | 1,798 ms |
| Updated | On | 14 | 349 ms | 1,205 ms |

A separate reconnect run loaded four frames from one participant and three from another in three seconds and scheduled 23 audio chunks. The browser reported no page exceptions. Logs included missing favicon requests and forbidden requests at shutdown. These counts show delivery and low throughput.

Samples are short and variable. The lower median with tracking on cannot establish that tracking is faster. Delay and frame delivery still need work under load. No physical camera, separate network, direct WebRTC or real audio latency result is claimed.

## Face verification to final attendance

The final Django run passed all 75 tests in 72.072 seconds with the real-model fixtures enabled. Dependency checks and migration checks passed.

The Django integration test posts public test portraits to the real verification endpoint using InsightFace buffalo_l. A different face at second two breaks the streak. Five seconds of matches from seconds three through eight complete verification. The test controls the clock and motion signal, with nine connected seconds out of ten. No attendance exists until class end. A repeat submission produces no duplicate. The test checks teacher live status, one automatic mark, class report, semester percentage, personal history and a forbidden student register request. A separate real-model test keeps an unmodified motion signal for a repeated still and confirms that verification stays pending. Natural motion, camera sampling, false accepts and false rejects with independent participants remain open.

## Reproduce

Cloud versions were Python 3.12.14, Django 5.2.20, Chromium 156 and Node 24. Use the project interpreter. If Django is missing, check the interpreter path before installing requirements into the virtual environment. Follow README.md for setup and MODEL_LICENSE.md for research use. Prepare the two framed public fixtures separately from the browser fixtures. Without the model fixture directory the real-photo tests skip.

```bash
source .venv/bin/activate
python -m django --version
python -m pip check
python manage.py check
python manage.py makemigrations --check --dry-run
GAZE_VISION_FIXTURES=/tmp/gaze-framed python manage.py test -v2
node scripts/rapid_air.mjs
node scripts/accuracy.mjs
node scripts/gesture_alpha.mjs
node scripts/quality.mjs
unset GAZE_VISION_FIXTURES
export CHROME_PATH=/usr/bin/chromium
ICE_SERVERS='[]' GAZE_DELAY_TEST=1 GAZE_BROWSER_SCRIPT=round1.cjs python scripts/browser_smoke.py
ICE_SERVERS='[]' GAZE_RELAY_ONLY=1 python scripts/browser_smoke.py
```

For physical acceptance use two devices on different networks with consent. Record connection mode, compare a visible running stopwatch with its remote image several times, and repeat with tracking enabled. Check short strokes, tool switching, permissions, reconnects and microphone clarity. Verify a real student through class end under varied lighting. Review technical absences before grading.
