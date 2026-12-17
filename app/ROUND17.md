# Round 17 upgrade and verification

Back up the existing installation. Extract into a new directory. Keep your private .env, database, media and licensed model files local. Follow README.md for dependency installation. Run python manage.py migrate and python run.py, then hard-refresh all classroom tabs. No new database migration is needed.

## Media

Keep RELAY_ENABLED=1 on the server for automatic recovery. If LiveKit disconnects or a visible camera has no advancing video for 12 seconds, the host client requests a switch for everyone. The teacher must be connected to the classroom. The class stays in Compatibility mode for the rest of that session, including later joins. This uses the authenticated Django WebSocket at approximately 5 frames per second. It is intended for small classes. Audio setup runs independently of video. The camera-off silhouette is in static/participant.svg.

A physical camera may be exclusive to one browser. Test by turning it off in one browser before opening it in the other. For separate machines use trusted HTTPS and a reachable LiveKit service as explained in ROUND8.md.

## Attendance

The teacher can use People → Edit attendance while teaching or Attendance on the class card during or after class. Choose Edit attendance on any saved roster row, select Present or Absent and save a reason. The latest override replaces the prior mark and reason. Explicit absence survives automatic finalization. Students outside the saved roster cannot be added through this form.

## Checks

Django ran 84 tests with 82 passes and two face-fixture skips. Ten Node suites passed. With Chromium and simulated devices, three clients displayed six remote views. After forcing a LiveKit disconnect, all six remote views switched to relay. The teacher-only and student-only camera tests passed. No physical webcam or Firefox verification was performed.

To repeat the recovery test with the launcher stopped and Playwright installed, run the following from the project directory on Linux with Chromium installed.

```bash
TEST_FALLBACK=1 CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=hub.cjs python scripts/browser_smoke.py
```
