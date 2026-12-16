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
