# G-Gaze Virtual Classroom — ChatGPT project handoff

**13 December 2026 · Round 8 · LiveKit media hub · physical acceptance pending**

## Start a new conversation

Upload this document and the [Round 8 source ZIP](https://github.com/muhammedadnaan/g_gaze/blob/main/G-Gaze-Round-8.zip). Use GitHub’s Download raw file button if needed. A private repository requires account access. If the source is unavailable, discuss the requirements from this file and ask for the archive before claiming to inspect code. The user can paste the following message.

> Continue G-Gaze as my software developer, alpha tester and beta tester. Read this handoff and inspect the attached source. First tell me which version you can actually verify. Compare it with my installed copy if available. Keep my data safe. Start with the three checks under “Next session”. Explain each finding in plain language with a reproducible example, expected and actual behavior, impact and a recommended fix. Discuss at most three bugs at a time and wait for agreement before changing behavior. Start new confirmed defects at Bug 21. Keep settled decisions unless new evidence requires review. Separate automated results from physical tests. Keep this college mini project simple and update the handoff after each round.

## Where we stopped

The user returned after exams with two backups, a saved list of classroom problems and a 5 November handoff. The work progressed through source comparison, baseline QA, five cumulative repair rounds, then GitHub export after chat downloads failed. This is a decision and evidence summary, not a verbatim transcript. The previous letter choices are captured by their intended behavior below.

**Round 8 implements the requested hub for a target of 10–30 participants.** See ROUND8.md first. Django passed 78 tests. Multi-device acceptance remains open. The default hub only serves browsers on the same computer. Public deployment remains deferred.

## Next session

1. **Identify the running copy.** Record the project path, interpreter, applied migrations and diagnostics. Compare with Round 8 before attributing old symptoms to the release. Do not overwrite the working installation.
2. **Reproduce student drawing and lag.** Use a teacher and two admitted students. Grant one, grant all, revoke one, then revoke all. Check remote strokes, a revoked user's inability to send new strokes, camera cleanup and manual restart. Record video mode and latency with tracking off and on.
3. **Check attendance end to end.** Use consenting test accounts. Interrupt the five-second match, reconnect, and finish just below and exactly at the participation threshold. Verify one final mark in the teacher register and only the student's own status in history. Never use unreviewed technical failures to grade real students.

## Version and source of truth

- `G-Gaze_Classroom_Updated.zip` was the older original. `g_gaze.zip` was the newer working backup, with migration 0005 and classroom lifecycle repairs. The missing `G-Gaze_Classroom_Air_Repair.zip` was described in the earlier capsule. Its intended improvements were reconstructed starting in Round 1.
- Round 8 includes Rounds 1–7, including the later scheduling changes. There is no need to install each ZIP in sequence. See `ROUND1.md` through `ROUND8.md` inside the ZIP. Older test notes refer to earlier versions.
- Round 8 ZIP SHA-256 is `1eceefc6aec4d840628beb2a8c8011e10670ddff5b4f1490901257334b94d023`.
- [GitHub main](https://github.com/muhammedadnaan/g_gaze). Commit `53753e2` exported Round 5 and `2aa9f3f` updated its handoff. The repository snapshot stores the application inside `G-Gaze-Round-8.zip`. Extract it before searching for code. `G-Gaze-Complete.zip` on main contains the same source ZIP and this updated handoff under its original filename, `G-Gaze-Mini-Capsule.md`. GitHub does not transfer conversation history, ChatGPT Project membership or model access. A new chat needs the relevant files or authorized access.
- The original backup included a populated `.env`, database and uploaded media. Keep it private. Rotate any exposed real keys. Never share credentials, OTPs, student records, face photos or private model files in a public repository or handoff.

## Product and architecture

G-Gaze is a two-role virtual classroom for MCA and MBA, semesters 1–4. The goal is a polished, responsive meeting experience with teacher-controlled admission, live audio/video, a shared air-drawing board and unobtrusive attendance. No separate administrator module was requested.

| Area | Implementation and files |
|---|---|
| Backend | Django, Daphne, Channels, SQLite, optional Redis. `config/settings.py`, `config/urls.py`, `classroom/models.py`, `classroom/views.py` |
| Accounts and mail | `classroom/accounts.py`, `classroom/forms.py`, `classroom/services.py`, `classroom/management/commands/send_notifications.py` |
| Meetings | Self-hosted LiveKit SFU with legacy mesh and compatibility opt-in. See `classroom/hub.py`, `static/hub.js` and `scripts/hub_server.py`. `classroom/consumers.py`, `static/meeting.js`, `static/quality.mjs`, `static/relay.js` |
| Whiteboard | Browser MediaPipe HandLandmarker, canvas, classic worker and synchronized strokes. `static/air-draw.js`, `static/hand-worker.js`, `static/gesture.mjs` |
| Identity and attendance | InsightFace buffalo_l, ONNX Runtime, OpenCV. `classroom/face_demo.py`, `classroom/vision.py`, `classroom/hold.py`, `classroom/participation.py`, `classroom/session_state.py` |
| Interface | `templates/classroom/`, `templates/registration/`, `static/meeting.css`, `static/live.js`. Visible dashboard regions refresh about every three seconds. |

## Original complaints and acceptance criteria

- Students could not air draw, the teacher saw shaky lines, and K appeared useless. The teacher must control drawing. Permission alone must never create a stroke. Check natural rightward movement across the preview, pointer and shared canvas before changing mirroring. Watch for jumping lines when a hand leaves and returns.
- The teacher reported delayed student video, especially while tracking. Both roles need working camera and microphone selection, retry, clear off states and responsive meeting controls. A blank video area or a stale pointer over an avatar is a failure.
- An accidental subject or schedule must be correctable. Keep class lists inside the owning teacher’s subject. Empty subjects can be deleted. A live class blocks removal. Removing a subject with history cancels scheduled classes and archives the subject under Past subjects, preserving reports.
- Only ongoing classes offer teacher rejoin. Ended cards must never offer classroom entry or unnecessary Details. Test a stale card, a bookmarked URL and a reconnect after ending. Keep the teacher’s per-class register accessible separately.
- Students need relevant upcoming/live classes and personal semester history with Present or Absent beside completed classes. Remove the stale course feed. Protect other students’ marks and teacher reports server-side. Teachers need per-class, subject and semester totals without email delivery diagnostics.
- Early QA found a contradictory ended record could offer Rejoin, a live class could lower finalized percentages, and later registrants could inherit absences. Keep these regression cases even after the fixes. Example: one attended completed class plus a newly started class must still show 100% for completed work.

## Decisions and implemented changes

### Round 1 — Drawing and camera

1. **Student permissions.** Teacher can allow everyone, disable everyone, allow a selected admitted student or revoke one student's permission. Group choices reset individual exceptions. The server checks each stroke. Granting access opens the student's board. Revoking keeps it visible for learning.
2. **Air Pen.** Start in tracking-only mode. D toggles drawing with the index finger. E toggles erasing with index and middle fingers. The tools are mutually exclusive and have buttons. K has no action. No pinch requirement. Background inference uses one frame at a time, approximately 480 pixels wide, adaptive smoothing and 80 ms stroke batching. Local preview and hand overlay are mirrored with corresponding canvas mapping.
3. **Cleanup.** Camera-off stops tracking, clears the pointer and releases the camera track. Camera-on reacquires video. Air Pen must be restarted manually. Closing the board or revoking permission also stops tracking. Existing drawings remain.

### Round 2 — Video and attendance

4. **Outgoing video.** Auto is the default. Manual targets are 240p/15, 360p/20, 480p/24 and 720p/30 fps. Auto considers bandwidth, packet loss, latency and browser limitations. Compatibility mode uses JPEG and PCM audio, up to 480 pixels wide and roughly 5.6 fps. These are targets and limits, not measured laptop performance.
5. **Silent verification.** No pop-ups, forced blinks, head turns or randomized tasks. Compare the student's face against their own reference. Initial cosine threshold 0.55. Require at least five seconds of matching samples plus observed natural head movement or a sampled blink. A mismatch, unusable frame or gap over two seconds resets the match window. Sampling attempts run at most every 500 ms with one request in flight. On success the browser stops attendance uploads. This experimental movement check can miss genuine users or accept replays. It is not validated anti-spoofing.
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

### Round 6 — Performance and verification

16. **Air drawing.** The preview dot and board cursor now follow the same filtered position. The filter catches up faster during deliberate movement. Stale worker results are discarded after 200 ms or a tool change. A gap over 200 ms starts a new segment. A slow device may show gaps instead of connecting unrelated strokes. The overlay reuses its canvas. Tracking remains manual.
17. **Media.** A completed ICE search with no candidates can request compatibility mode before the 16-second watchdog. The relay encodes one JPEG at a time asynchronously, avoids duplicate video timestamps, and skips frames under network backpressure. It caps queued audio rather than scheduling overlapping speech and cancels queued playback when stopped. Each media packet still requires current classroom authorization. The server checks membership and class state together and skips self-delivery.
18. **Face checks.** During verification, capture requests at least a 480p target even when the outgoing video target is smaller. WebRTC scales outgoing frames separately. Capture is best effort. Camera sampling uses asynchronous JPEG encoding, skips repeated timestamps, respects the server cooldown and times out stalled requests. Two consistent initial poses reduce spurious motion from a noisy first frame. Reopening after more than one second or lost landmarks no longer counts as a blink. The five-second rule, 0.55 threshold, silent operation and teacher review remain.

### Round 7 — Air Pen and acceptance tests

19. **Rapid switching.** Every tool change invalidates earlier frames even when returning to the original mode. The failing Draw → Erase → Draw case and three related transitions pass. The release also bounds outstanding compatibility media using server acknowledgements. Update backend and browser together and hard-refresh. No migration from Round 6 is needed.

See ROUND7.md for the test method. The prior Round 6 archive is available in commit `0b8c9f4`. Continue with physical acceptance and investigation of relay delay before declaring readiness.

### Round 8 — Q20 central media hub

20. The user chose 10–30 participants and accepted a self-hosted LiveKit SFU, teacher and active speaker with a selectable grid, and unified startup. The previous release is commit `8cfefaf`. Install updated requirements including PyJWT and run `python run.py`. The browser SDK is bundled. The launcher uses livekit-server on PATH or downloads a pinned server on first use on x86-64 Linux. No permanent keys are needed locally. The hub uses ports 7880–7882. An external hub, trusted HTTPS/WSS and network setup are necessary for separate devices. Set room.auto_create to false on an external SFU. Django grants room access after admission, and ending or expiring a class deletes the media room. Legacy mesh and JPEG fallback require explicit legacy startup. Prior rounds describe earlier behavior.

## Ubuntu setup and data safety

Last known main laptop path is `~/FINALE/G-Gaze_Integrated_Classroom/g_gaze`. The user previously used VS Code, Python 3.13.3, Django 5.2.18, Daphne 4.2.3 and `.venv`. Cloud testing used Python 3.12.14, Django 5.2.20, Daphne 4.2.3 and Chromium. Older copies exist under `~/G_Gaze_Complete_Project V1/`, `~/G-Gaze_Classroom_Updated` and `~/G-Gaze_Backup`. Verify the path and interpreter before diagnosing a failure.

1. Finish live classes and stop the correct server with Ctrl+C. Ctrl+Z suspends it. If port 8000 is busy, identify the process first.
2. Back up the entire working directory, including hidden files. Extract Round 8 separately and merge its inner `g_gaze/` contents into the correct working folder. Preserve `.env`, `db.sqlite3`, `media/`, `.venv/` and licensed model weights.
3. Activate the existing virtual environment. For a fresh environment create it with `python3 -m venv .venv` and install `python -m pip install -r requirements.txt`. The cloud build needed `CC=gcc CXX=g++` when clang++ was unavailable.
4. From the directory containing `manage.py`, run the following after checking configuration.

```bash
cd ~/FINALE/G-Gaze_Integrated_Classroom/g_gaze
source .venv/bin/activate
python -m pip install -r requirements.txt
python -V
python manage.py showmigrations classroom
python manage.py migrate
python manage.py check
python manage.py diagnose
python run.py
```

Open `http://127.0.0.1:8000/` in Chrome or Edge. Allow camera and microphone. Refresh both browsers with Ctrl+Shift+R. The launcher starts Django, LiveKit and the notification/expiry worker. Plain runserver without LiveKit settings uses legacy mode. If using runserver separately, also run `python manage.py send_notifications --watch` in the same environment.

**Migration history.** 0006 drawing permissions, 0007 participation, 0008 cohorts, 0009 admission numbers, 0010 email codes and 0011 schedule updates. Rounds 5–8 require no new migrations. Migration 0008 reconstructs missing intake years and historical rosters from available dates. It is forward-only. Review legacy records, especially January transitions. Restore the whole backup for rollback. A disposable migration test preserved 2 accounts, 3 subjects, 7 classes, 5 attendance marks and 577 stroke segments from the original backup.

## Private configuration checklist

- Set private `SECRET_KEY`, `MCA_TEACHER_KEY` and `MBA_TEACHER_KEY` in the local environment. Blank department keys disable new teacher registrations for the relevant department. Set `RESTRICT_STUDENT_EMAIL=1` and `ALLOWED_STUDENT_DOMAINS=chintech.ac.in` only if restricting signups. Default time zone is Asia/Kolkata.
- **Face models.** The user confirmed non-commercial research use and accepted the model terms for testing. Review `MODEL_LICENSE.md` before other use. For authorized use set `INSIGHTFACE_LICENSE_ACCEPTED=1` and `FACE_COSINE_THRESHOLD=0.55`. Under `~/.insightface/models/buffalo_l/` install `det_10g.onnx` and `w600k_r50.onnx`, plus `2d106det.onnx` for blink landmarks. If using `INSIGHTFACE_ROOT`, point it to the parent of `models/`. Weights are excluded from the ZIP. Missing models block student photo validation.
- **Brevo.** SMTP backend `django.core.mail.backends.smtp.EmailBackend`, host `smtp-relay.brevo.com`, port 587, TLS enabled, `EMAIL_AUTOSEND=1`. Keep the SMTP login, SMTP key and verified sender in `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and `DEFAULT_FROM_EMAIL`. The last known laptop error was **525 5.7.1 Unauthorized IP address**. Check the actual sender's public IP against Brevo authorization. No subsequent real delivery was confirmed. Use a single approved recipient for testing. In private local development only, DEBUG and the console backend can print OTPs to the server terminal. Keep those logs private.
- **Deployment.** Localhost links work only on the same device. Set `PUBLIC_BASE_URL` to a reachable HTTPS address before remote invitations. The proposed domain g-gaze.in was never confirmed owned. Check HTTPS, secure WebSockets, ICE/TURN, database and worker configuration before deployment.

## Evidence and next acceptance checks

**Round 8 cloud run** — 78 Django tests passed with model fixtures. Three synthetic Chromium sessions received hub audio and video, switched layouts, synchronized drawing, revoked permission, restarted the camera and closed the class. Two six-second remote video measurements showed estimated medians of 169 and 257 ms with 52 and 23 frame callbacks. Delivery was variable. A separate native test connected one synthetic 320×180 video and audio publisher with 29 subscribers. All 29 decoded both streams and an old join token failed after deletion. Test 30 active cameras, concurrent face verification, sustained playback and real cross-network devices separately. See ROUND8.md for commands.

**Round 7 cloud run** — Django 5.2.20 in the existing virtual environment passed all 75 tests. Real model comparisons with controlled motion and clock passed through final attendance, reporting and student privacy. Real blink and head movement acceptance remains open. Three Chromium clients passed permission changes and synchronized controlled drawing in isolation. The first run under simultaneous model testing missed the six-second board deadline. Eight-second compatibility samples from capture to remote image load gave 715 ms median with tracking off (7 frames) and 349 ms with tracking on (14 frames). These short runs do not isolate tracking overhead. Direct WebRTC and physical device delay remain unverified.

**Round 6 cloud run** — 74/74 Django tests passed. See ROUND6.md for commands and scope.

- A synthetic horizontal sweep covered 70% of a 1280-pixel board in one second. Mean absolute horizontal error in pixels fell from 47.07 to 11.39 at 15 fps, 48.45 to 16.63 at 30 fps and 49.13 to 20.66 at 60 fps. These isolate filter lag. They exclude camera capture, pose estimation, rendering and network time.
- Chromium automated clients used fake devices. The drawing test uses worker inference and injects controlled coordinates for draw and erase. An initial software graphics run stalled. The focused rerun disabled GPU acceleration.
- Direct WebRTC timed out in this cloud. An independent Chromium ICE probe gathered zero candidates. The three-client compatibility run received 16 and 17 image loads across two remote feeds and scheduled 58 audio chunks over three seconds after reconnect. Playback scheduling does not measure audible quality. Favicon 404s and denied requests around class ending appeared in browser logs.
- With buffalo_l on CPU, four variants of one framed public portrait matched (cosine 0.99217–0.99821). Another portrait scored -0.00324. The altered still sequence did not establish motion. Scores are not probabilities. These fixtures cannot validate accuracy for a student population or prove replay resistance.

**Round 5 cloud run** — 70/70 Django tests passed in 33.3 seconds with research models and a closer-framed public photo fixture. Two concurrent scheduling requests produced one class. Browser tests across rounds covered teacher/student access, live updates, three-client compatibility media, controlled drawing, camera restart, teacher departure/rejoin, editing, cancellation and manual approval. SMTP testing used a local sink. Some timing tests used controlled clocks. These outcomes do not establish that every feature works on the laptop.

```bash
python manage.py test -v2
node scripts/rapid_air.mjs
node scripts/accuracy.mjs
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

## Remaining work in groups of three

| Group | Three checks | What to record |
|---|---|---|
| A · Classroom | 1. Air drawing with real hands. 2. Cross-network video and audio. 3. Face matching in different lighting. | Device, browser, camera, WebRTC or relay, frame rate, delay, gesture direction, jitter and incorrect matches. |
| B · Reliability | 4. False rejections and replay resistance. 5. Brevo delivery. 6. Standalone face-demo 503. | Review genuine still users and consented test cases. Separate SMTP acceptance from receipt. Obtain the separate demo source, sanitized response and traceback before diagnosing it. |
| C · Timing | 7. Simultaneous students. 8. Network loss and rejoin. 9. Restart during delayed email delivery. | Measure load and stale state. Test both sides of the 30-minute limit. Check for missing, stranded or duplicate mail jobs before and after the three-minute deadline. |
| D · Readiness | 10. Intake rollover. 11. Mobile layouts. 12. Biometric privacy. | Review legacy cohorts around January, small-screen controls, access, consent, retention, deletion and manual attendance review. |

### Troubleshooting boundaries

- The old standalone demo had model import or loading failures and a reference upload that did not progress. Its server was suspended. The integrated application has a different path and interpreter. A historical ml_dtypes 0.6.0 installation does not diagnose a new failure. Check the actual interpreter and model loading before changing packages.
- Brevo previously worked and then rejected the sending IP. An IP change is plausible but unconfirmed. Check from the actual sending machine. Restarting Django or refreshing the browser cannot authorize that IP. Do not send real messages without permission.
- Two browser profiles on one laptop are useful for roles and synchronization. Shared CPU, camera contention and background throttling can distort results. Keep both windows visible and prevent audio feedback. For performance claims use separate devices.
- Stop the correct server with Ctrl+C. Ctrl+Z suspends it. If port 8000 is occupied, identify its owner before stopping anything. Keep one working installation and avoid running duplicate workers.

### Record the next finding

Use Bug 21 only after reproduction. Record the build, test environment, roles, preconditions, steps, expected and actual results, affected modules, evidence, decision, patch, regression result and remaining real-device checks. Reopen a known issue under its original number if it regresses. Redact credentials and personal data. Keep the next release cumulative.
