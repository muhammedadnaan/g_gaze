# G-Gaze integration test record

## Alpha testing

Executed on a disposable Django SQLite database. 36 tests passed, one optional real-model fixture test skipped. The controlled recognition tests supply known match outcomes and server times so early or duplicate attendance is detectable. The independent Node gesture check also passed.

| Scenario | Observed result |
| --- | --- |
| Match twice, mismatch, then match for five seconds | No early attendance. Exactly one row after the complete new window. Repeated submission kept the count at one. |
| Missing or unusable frame, long gap, wrong semester, unadmitted student, ended class | Window reset or request refused. No new attendance. |
| Teacher opens the live attendance panel and student opens the same state endpoint | Teacher receives the marked status. Student response omits the identity list. |
| Schedule a class with students in two semesters and two departments | A local SMTP server accepted only the matching semester and department recipient. The outbox and retry tests also passed. |
| Gesture classification and mapping | Index alone, both fingers, wrong mode, erase dwell, jump reset and small-motion suppression passed with known inputs. |

## Automated classroom walkthroughs

Ran Chromium with separate authenticated teacher and student sessions and simulated cameras and microphones. A teacher scheduled a class while a student kept the dashboard open. The class appeared without navigation. The student's direct attempt to open the teacher report returned HTTP 403.

The three-participant room passed bidirectional video and audio, teacher admission, board sync, model initialization, compatibility fallback, reconnect and end-for-all. A controlled fingertip exercised the real D/E handlers, canvas, WebSocket and remote board. The remote participant received the drawn dot and saw it disappear when erased. The completed run reported zero uncaught page errors. Physical webcam tracking quality was not measured.

Teacher-only class registers, personal student status and preservation of completed attendance on subject removal passed server checks.

## Beta session to run with real users

Use one teacher and two consenting students from different semesters on their own devices. Keep the teacher report and student dashboards open throughout. Record actual result, device, and time for each row.

| User task | Acceptance condition |
| --- | --- |
| Teacher schedules and starts a class | Correct-semester student sees the invitation and receives the Brevo email. Other semester receives no email. Check the real inbox and provider log. |
| Admitted student faces the camera, turns away before five seconds, then returns | Teacher sees no early mark. A fresh five-second matching run creates one row. Rejoin preserves that count. |
| Another person appears or two people enter the frame | Attendance is withheld. The teacher sees the check status. Record false accepts, false rejects and detection failures before choosing a classroom threshold. |
| Teacher and student use the board | Index-only with D draws; two fingers with E erase. Turning a mode off or leaving the tracking area lifts the pen. Check smoothness with automatic smoothing and verify the other device sees the same board. |
| Open the meeting on a phone and a laptop | Participants can reach mic, camera, board and leave controls, hear one another, and follow changes without refreshing. |

Real-world beta participation, real Brevo delivery, and biometric accuracy are pending. The supplied face archive contains code and no model weights. Five seconds of matching images does not provide liveness detection.

## Reproduce

Activate the project environment and run:

    python manage.py test classroom
    node scripts/gesture_alpha.mjs

With Playwright and Chromium installed:

    GAZE_BROWSER_SCRIPT=beta_scenarios.cjs python scripts/browser_smoke.py
    python scripts/browser_smoke.py

For real-face fixture checks, configure the permitted model and set GAZE_VISION_FIXTURES as described in README.md.


# Round 15 — tested incremental Air Pen update
Base: supplied Round 14 archive, integrity checked.
Changes: stronger motion-adaptive filter; worker capture width adapts between 320 and 480 pixels (never upscales); stale frames remain rejected at 200 ms; fallback after six consecutive stale frames rather than three; short missed detection tolerance 180 ms, with recovery limited by time and displacement; cache-busted imports.
Fresh Node tests: nine suites passed (eight existing plus round15_precision). Synthetic mean horizontal errors at 15/30/60 FPS: 4.73/7.61/10.33 pixels; previous 5.86/9.24/12.27 as reported in earlier review, not independently rerun here.
Python syntax: all files parsed. Django runtime, browser, physical camera, network latency and cross-device tests not performed.
Not implemented: automatic calibration, multi-hand identity locking, curve interpolation, direct-path adaptive resolution. Existing straight-segment renderer and batching retained to avoid untested changes to shared board protocol. This is an incremental release, not full completion of the proposed scope.
No database migrations or backend changes. Keep old .env and database backed up; do not run both servers on same ports.


# Round 16 — remote media and participant status (beta)
Changes: automatic LiveKit subscriptions, disable adaptive stream pausing, attach camera tracks independently of signaling, check frame progress, avatar silhouettes, camera/mic indicators on tiles and text in People panel. Focus view retains subscriptions (higher bandwidth). No backend or attendance policy changes.
Tests: all 10 scripts/*.mjs passed, including new mocked hub regression. Python AST syntax checks passed (52 files); meeting.js and hub.js Node syntax checks passed. Django, real LiveKit browser integration, physical camera and separate-device tests not run. Exact original root cause not established. Status is based on signaling, publication and playback progress; waiting for video is not proof of network failure. Camera unavailable vs intentional off is not fully distinguished. Round 15 pending calibration/hand locking/curve interpolation remain pending.
Run existing scripts/hub.cjs with configured test server and Playwright; verify actual camera toggles, audio, whiteboard, reconnect and all remote views. Do not use production accounts for browser smoke tests.
