# G-Gaze Virtual Classroom — Mini handoff capsule

**Updated 12 December 2026 · Round 5 · 15 tracked issues addressed · 70 Django tests passed in the final cloud run**

## Start here in a new chat

Attach this file and **`G-Gaze-Round-5.zip`** together. The ZIP contains the complete cumulative application under `g_gaze/`. This capsule records decisions, evidence and remaining work. It supersedes the 5 November handoff.

> Continue G-Gaze from Round 5. First identify which copy is actually running and compare it with the archive. Preserve my database, settings, photos and virtual environment. Work as a developer and alpha/beta tester. Reproduce issues, explain them in plain language and discuss three at a time before implementing the agreed changes. Keep the college mini project simple. Report automated results separately from real-device observations. Continue numbering new confirmed bugs from 16.

**Next priority:** validate the combined release on the Ubuntu laptop and two separate devices. Installation of Round 5 on the laptop has not been confirmed. Real Brevo delivery and direct cross-network video remain open. Public deployment is deferred.

## Version and source of truth

- `G-Gaze_Classroom_Updated.zip` was the older original. `g_gaze.zip` was the newer working backup, with migration 0005 and classroom lifecycle repairs. The missing `G-Gaze_Classroom_Air_Repair.zip` was described in the earlier capsule. Its intended improvements were reconstructed starting in Round 1.
- Round 5 includes Rounds 1–4, including the later scheduling changes. There is no need to install each ZIP in sequence. See `ROUND1.md` through `ROUND5.md` inside the ZIP. Older test notes refer to earlier versions.
- Round 5 ZIP SHA-256 is `fd5d8c0d6fdbfea27272cb95047795051dea966ae0563580ef6e936e7e7a7e98`.
- GitHub repository `muhammedadnaan/g_gaze`. The cloud checkout inspected for this handoff had only `README.md` at `a01bd01`. The five rounds were delivered as ZIPs. No project code was pushed. ChatGPT Project conversations and Codex history do not automatically synchronize through GitHub.
- The original backup included a populated `.env`, database and uploaded media. Keep it private. Rotate any exposed real keys. Never share credentials, OTPs, student records, face photos or private model files in a public repository or handoff.

## Product and architecture

G-Gaze is a two-role virtual classroom for MCA and MBA, semesters 1–4. The goal is a polished, responsive meeting experience with teacher-controlled admission, live audio/video, a shared air-drawing board and unobtrusive attendance. No separate administrator module was requested.

| Area | Implementation and files |
|---|---|
| Backend | Django, Daphne, Channels, SQLite, optional Redis. `config/settings.py`, `config/urls.py`, `classroom/models.py`, `classroom/views.py` |
| Accounts and mail | `classroom/accounts.py`, `classroom/forms.py`, `classroom/services.py`, `classroom/management/commands/send_notifications.py` |
| Meetings | WebRTC, WebSocket signaling and compatibility relay. `classroom/consumers.py`, `static/meeting.js`, `static/quality.mjs`, `static/relay.js` |
| Whiteboard | Browser MediaPipe HandLandmarker, canvas, classic worker and synchronized strokes. `static/air-draw.js`, `static/hand-worker.js`, `static/gesture.mjs` |
| Identity and attendance | InsightFace buffalo_l, ONNX Runtime, OpenCV. `classroom/face_demo.py`, `classroom/vision.py`, `classroom/hold.py`, `classroom/participation.py`, `classroom/session_state.py` |
| Interface | `templates/classroom/`, `templates/registration/`, `static/meeting.css`, `static/live.js`. Visible dashboard regions refresh about every three seconds. |

## Decisions and implemented changes

### Round 1 — Drawing and camera

1. **Student permissions.** Teacher can allow everyone, disable everyone, allow a selected admitted student or revoke one student's permission. Group choices reset individual exceptions. The server checks each stroke. Granting access opens the student's board. Revoking keeps it visible for learning.
2. **Air Pen.** Start in tracking-only mode. D toggles drawing with the index finger. E toggles erasing with index and middle fingers. The tools are mutually exclusive and have buttons. K has no action. No pinch requirement. Background inference uses one frame at a time, approximately 480 pixels wide, adaptive smoothing and 80 ms stroke batching. Local preview and hand overlay are mirrored with corresponding canvas mapping.
3. **Cleanup.** Camera-off stops tracking, clears the pointer and releases the camera track. Camera-on reacquires video. Air Pen must be restarted manually. Closing the board or revoking permission also stops tracking. Existing drawings remain.

### Round 2 — Video and attendance

4. **Outgoing video.** Auto is the default. Manual targets are 240p/15, 360p/20, 480p/24 and 720p/30 fps. Auto considers bandwidth, packet loss, latency and browser limitations. Compatibility mode uses JPEG and PCM audio, up to 480 pixels wide and roughly 5.6 fps. These are targets and limits, not measured laptop performance.
5. **Silent verification.** No pop-ups, forced blinks, head turns or randomized tasks. Compare the student's face against their own reference. Initial cosine threshold 0.55. Require at least five seconds of matching samples plus observed natural head movement or a sampled blink. A mismatch, unusable frame or gap over two seconds resets the match window. Sampling attempts run every 500 ms with one request in flight. On success the browser stops attendance uploads. This experimental movement check can miss genuine users or accept replays. It is not validated anti-spoofing.
6. **Participation.** Automatic attendance requires verification and sufficient connected time. Teachers set 1–100% when scheduling, default 60%. Count admitted connection intervals before and after verification, including camera-off time. Reconnects accumulate and overlapping tabs count once. Heartbeats run every five seconds. Gaps over 15 seconds are excluded. Connected time does not establish attention. Finalize at class end. Teachers may manually approve an admitted, eligible student with a required reason, timestamp and teacher identity. The reason remains private.

### Round 3 — Enrollment, batches and class state

7. **Eligibility.** Freeze the roster at class start. A student registering mid-class may be admitted for learning only. Their attendance starts with the next class. No retroactive absences. Completed classes alone count toward subject and semester percentages.
8. **Automatic admission-year grouping.** Department → intake → semester → subject → class. Two semesters per year are assumed. Default intake is the local current year for semesters 1–2 and the previous year for 3–4. Students can correct it during signup. Teachers select automatically discovered intakes. Semester promotion is separate and has no configured calendar. Different intakes can reuse subject names. Reusing an archived name within the same intake restores it.
9. **Classroom lifecycle.** Scheduled → Live → Ended, or Scheduled → Cancelled. Teachers manage their own subjects and admit or decline students. Leave temporarily, End class for everyone and Cancel are distinct. Teachers can rejoin a live class from its subject. Host heartbeat runs every 20 seconds. After 30 minutes without contact, expiry uses the last host contact as the effective end. If the teacher returns in time the same class continues. Ended classes never offer Rejoin. Saved room URLs and sockets are blocked. Students see only their own Present/Absent history. No stale course feed, teacher register or email diagnostics in student history.

### Round 4 — Scheduling, email and accounts

10. **Invitations and corrections.** Scheduling updates dashboards immediately. The first invitation is due three minutes after creation. Editing during that window preserves the original deadline and sends the latest details once. Later time changes send rescheduling notices. Other class edits send updates. A subject rename alone is silent. Only the owner can rename, edit or cancel. Cancellation suppresses pending invitations and sends a notice without a join link. Starting early sends only the live notification. No ten-minute reminder. Recipients match department, intake and semester. The worker checks about every five seconds and retries failed delivery up to three attempts. SMTP acceptance does not guarantee inbox delivery.
11. **Students.** New accounts require a unique admission number, name, username, verified email, department, semester, reference photo and password. Admission numbers retain leading zeros and normalize letters to uppercase. Existing accounts may have blank numbers. Sign-in uses usernames. Optional domain filtering does not verify enrollment with a college database.
12. **Teachers and recovery.** Teachers use a private department code and email OTP. No faculty list, employee ID, semester or photo. Both roles verify email before signup and can reset passwords. Six-digit codes last five minutes, allow five attempts and have a 60-second resend cooldown. Complete the form within 15 minutes of verification. Password changes invalidate older Django login sessions.

### Round 5 — Regression fixes

13. **Duplicate scheduling.** Client submit protection and a server check prevent a second scheduled/live class with the same subject, case-insensitive title and start time. Other classes at the same start time trigger a warning. Full overlap detection would require planned end times.
14. **Percentage precision.** Teacher registers show two decimals and an absence explanation. At a 60% minimum, 599.6 of 1,000 seconds is 59.96% and absent. Exactly 600 seconds qualifies if verified. Values just below the threshold cannot round up to a misleading pass.
15. **Verification cutoff.** Only a successful sample within the effective class interval qualifies automatically. Verification after the last host contact is excluded if the teacher never returns. Manual review remains available. Round 5 did not rewrite earlier marks or remove existing duplicate classes.

## Ubuntu setup and data safety

Last known main laptop path is `~/FINALE/G-Gaze_Integrated_Classroom/g_gaze`. The user previously used VS Code, Python 3.13.3, Django 5.2.18, Daphne 4.2.3 and `.venv`. Cloud testing used Python 3.12.14, Django 5.2.20, Daphne 4.2.3 and Chromium. Older copies exist under `~/G_Gaze_Complete_Project V1/`, `~/G-Gaze_Classroom_Updated` and `~/G-Gaze_Backup`. Verify the path and interpreter before diagnosing a failure.

1. Finish live classes and stop the correct server with Ctrl+C. Ctrl+Z suspends it. If port 8000 is busy, identify the process first.
2. Back up the entire working directory, including hidden files. Extract Round 5 separately and merge its inner `g_gaze/` contents into the correct working folder. Preserve `.env`, `db.sqlite3`, `media/`, `.venv/` and licensed model weights.
3. Activate the existing virtual environment. For a fresh environment create it with `python3 -m venv .venv` and install `python -m pip install -r requirements.txt`. The cloud build needed `CC=gcc CXX=g++` when clang++ was unavailable.
4. From the directory containing `manage.py`, run the following after checking configuration.

```bash
cd ~/FINALE/G-Gaze_Integrated_Classroom/g_gaze
source .venv/bin/activate
python -V
python manage.py showmigrations classroom
python manage.py migrate
python manage.py check
python manage.py diagnose
python run.py
```

Open `http://127.0.0.1:8000/` in Chrome or Edge. Allow camera and microphone. Refresh both browsers with Ctrl+Shift+R. The launcher starts the server and notification/expiry worker. If using runserver separately, also run `python manage.py send_notifications --watch` in the same environment.

**Migration history.** 0006 drawing permissions, 0007 participation, 0008 cohorts, 0009 admission numbers, 0010 email codes and 0011 schedule updates. Round 5 adds no migration. Migration 0008 reconstructs missing intake years and historical rosters from available dates. It is forward-only. Review legacy records, especially January transitions. Restore the whole backup for rollback. A disposable migration test preserved 2 accounts, 3 subjects, 7 classes, 5 attendance marks and 577 stroke segments from the original backup.

## Private configuration checklist

- Set private `SECRET_KEY`, `MCA_TEACHER_KEY` and `MBA_TEACHER_KEY` in the local environment. Blank department keys disable new teacher registrations for the relevant department. Set `RESTRICT_STUDENT_EMAIL=1` and `ALLOWED_STUDENT_DOMAINS=chintech.ac.in` only if restricting signups. Default time zone is Asia/Kolkata.
- **Face models.** The user confirmed non-commercial research use and accepted the model terms for testing. Review `MODEL_LICENSE.md` before other use. For authorized use set `INSIGHTFACE_LICENSE_ACCEPTED=1` and `FACE_COSINE_THRESHOLD=0.55`. Under `~/.insightface/models/buffalo_l/` install `det_10g.onnx` and `w600k_r50.onnx`, plus `2d106det.onnx` for blink landmarks. If using `INSIGHTFACE_ROOT`, point it to the parent of `models/`. Weights are excluded from the ZIP. Missing models block student photo validation.
- **Brevo.** SMTP backend `django.core.mail.backends.smtp.EmailBackend`, host `smtp-relay.brevo.com`, port 587, TLS enabled, `EMAIL_AUTOSEND=1`. Keep the SMTP login, SMTP key and verified sender in `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and `DEFAULT_FROM_EMAIL`. The last known laptop error was **525 5.7.1 Unauthorized IP address**. Check the actual sender's public IP against Brevo authorization. No subsequent real delivery was confirmed. Use a single approved recipient for testing. In private local development only, DEBUG and the console backend can print OTPs to the server terminal. Keep those logs private.
- **Deployment.** Localhost links work only on the same device. Set `PUBLIC_BASE_URL` to a reachable HTTPS address before remote invitations. The proposed domain g-gaze.in was never confirmed owned. Check HTTPS, secure WebSockets, ICE/TURN, database and worker configuration before deployment.

## Evidence and next acceptance checks

**Final cloud run:** 70/70 Django tests passed in 33.3 seconds with research models and a closer-framed public photo fixture. Two concurrent scheduling requests produced one class. Browser tests across rounds covered teacher/student access, live updates, three-client compatibility media, controlled drawing, camera restart, teacher departure/rejoin, editing, cancellation and manual approval. SMTP testing used a local sink. Some timing tests used controlled clocks. These outcomes do not establish that every feature works on the laptop.

```bash
python manage.py test classroom -v2
node scripts/gesture_alpha.mjs
node scripts/quality.mjs
CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=beta_scenarios.cjs python scripts/browser_smoke.py
```

Other focused browser scripts are `round1.cjs`, `round2.cjs`, `round3.cjs` and `ended_room_regression.cjs`. Use the same harness with Playwright installed. The real-photo test skips without `GAZE_VISION_FIXTURES`. The original astronaut image had an 89-pixel-wide face, below the 100-pixel minimum. The passing fixture used rows 0–319, columns 65–384 resized to 512 × 512, plus the different-person portrait. Keep the original fixture separate.

| Priority | What still needs evidence |
|---|---|
| 1. Local readiness | Confirm installed release, migrations, teacher codes, model loading, account recovery and a real Brevo delivery. The separate standalone face demo previously returned HTTP 503 at /api/reference/. Its root cause remains unknown. |
| 2. Video and drawing | Test two physical devices on different networks. Earlier direct WebRTC tests gathered no usable ICE candidates in the cloud. Check actual mode, frame rate, latency, sound, reconnects, real hand direction, jitter, tracking cleanup and permission revocation. Two tabs sharing one camera cannot prove this. |
| 3. Attendance fairness | Test independent consenting participants, glasses, lighting, still faces, replay attempts, slow inference, simultaneous students, background tabs and disconnects. One repeated still remained pending in the new test. No population-level accuracy or replay resistance has been established. Review technical absences before grading. |
| 4. Robustness | Test mobile layouts, server restarts during the three-minute window, failed email retries, cohort rollover and larger classrooms. Protect biometric data, explain processing, provide review and agree retention rules before real student use. |

**Working agreement:** keep fixes proportionate to a college mini project. Preserve the two-role design, silent attendance and teacher-only reports. Ask before sending real messages, publishing code or deploying. Keep new versions cumulative, label what was actually tested, and update this capsule when a new round is delivered.
