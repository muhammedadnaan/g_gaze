# G-Gaze Virtual Classroom

**Round 17** adds media fallback and editable attendance. See [upgrade and test notes](ROUND17.md).
**Round 14** improves participant video and Air Pen tracking. See [upgrade and validation notes](ROUND14.md).

**Round 13:** Safe break-before-make Air Pen switching. See [Round 13](ROUND13.md).

**Round 12:** Complete cumulative release. New classes use a fixed 60% connected-time threshold plus face verification. Scheduling and editing no longer expose a percentage input. See [Round 12](ROUND12.md).

**Round 8** uses a self-hosted LiveKit media hub. See [startup, network requirements and test evidence](ROUND8.md). Existing installations must update dependencies, including PyJWT. The browser SDK is bundled. LiveKit Server is installed separately or fetched on first local launch on Linux x86-64.

A Django classroom with separate teacher/student workspaces, teacher admission, video calls, a shared air-drawing board, photo-to-camera attendance, and email notifications. The meeting layout follows familiar Google Meet interaction patterns; this is an independent application.

## Before starting the integrated project

For an upgrade, back up and copy your existing database, media folder and .env as described below. The uploaded archives contain no buffalo_l weights. Use the same permitted weights as the face demo. In Ubuntu the default paths are:

    ~/.insightface/models/buffalo_l/det_10g.onnx
    ~/.insightface/models/buffalo_l/w600k_r50.onnx

If you need to obtain the weights, use the official [InsightFace v0.7 release](https://github.com/deepinsight/insightface/releases/tag/v0.7) after reviewing MODEL_LICENSE.md. If both files are one level up, create the buffalo_l directory and copy the files into it. Read MODEL_LICENSE.md. For permitted use set INSIGHTFACE_LICENSE_ACCEPTED=1 in g_gaze/.env. If your model root is elsewhere, set INSIGHTFACE_ROOT to the directory containing models/. Run python manage.py diagnose from the activated environment before registering a student. The demo's Python 3.11 environment is a good starting point for a fresh installation. If your standalone demo already recognizes faces, reuse its interpreter and installed model dependencies and install the missing classroom packages.

## Ubuntu + VS Code: new installation

Extract the ZIP and open the **g_gaze** folder in VS Code. Run these commands in its terminal:

```bash
sudo apt update
sudo apt install python3-venv python3-pip build-essential python3-dev
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Only create .env if you do not already have one:
[ -f .env ] || cp .env.example .env
python manage.py migrate
python manage.py diagnose
python run.py
```

Open **http://127.0.0.1:8000** in Chrome or Edge. Allow camera and microphone access. Keep the terminal running; Ctrl+C stops Django, the local hub and the email retry worker. Node is not needed to run the application. The classroom logic and browser scenarios were tested using Python 3.12. Real face inference requires the model setup above.

For later runs:

```bash
source .venv/bin/activate
python run.py
```

## Upgrade an existing installation safely

1. Stop the old server and worker. Back up the entire old project folder.
2. Extract this ZIP to a **new folder**. Do not run it inside the old environment.
3. Copy your old `.env`, `db.sqlite3`, and entire `media/` directory into the new `g_gaze` folder. These contain your credentials, accounts/classes, and reference photographs. The ZIP does not contain replacements for them.
4. Create a new `.venv`, install requirements, and run `python manage.py migrate`. Migration `0003` adds the attendance timing fields; old users, classes, and attendance records remain.
5. Keep your existing SMTP settings. Add `EMAIL_AUTOSEND=1`, `RELAY_ENABLED=1`, and `FACE_COSINE_THRESHOLD=0.55` if desired; these are already the defaults. The old `FACE_THRESHOLD` setting is no longer used.
6. Run `python manage.py diagnose` and `python run.py`. Hard-refresh open browser tabs with Ctrl+Shift+R to load the new meeting scripts.

Do not copy the old `static/`, `models/`, or Python environment over the new files. Existing photographs must contain one clearly visible face; teachers can see reference-photo errors in the live Attendance panel.

## Real email with Brevo

In the local `.env`, configure:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp-relay.brevo.com
EMAIL_PORT=587
EMAIL_USE_TLS=1
EMAIL_HOST_USER=YOUR_BREVO_SMTP_LOGIN
EMAIL_HOST_PASSWORD=YOUR_BREVO_SMTP_KEY
DEFAULT_FROM_EMAIL=YOUR_VERIFIED_SENDER_ADDRESS
EMAIL_AUTOSEND=1
PUBLIC_BASE_URL=http://127.0.0.1:8000
```

Use the SMTP login from Brevo's SMTP settings and its **SMTP key**, not an API key. `DEFAULT_FROM_EMAIL` is your verified sender address; it is not the `@smtp-brevo.com` login. Keep the key in `.env` and never include it in a shared ZIP. See [Brevo's SMTP instructions](https://help.brevo.com/hc/en-us/articles/7924908994450-Send-transactional-emails-using-Brevo-SMTP).

Restart the application after editing `.env`. In a separate activated terminal, send a test to your own address:

```bash
python manage.py send_test_email --to YOUR_OWN_EMAIL_ADDRESS
```

Check the inbox, spam folder, and Brevo delivery log. `sent` in delivery records means the SMTP server accepted the message, not proof of inbox delivery. An explicitly configured console backend marks mail `simulated` and does not send real email.

New scheduled classes appear immediately. The invitation worker releases the latest version three minutes after creation. Later edits send an update. Cancellation suppresses pending invitations and sends a cancellation notice. `run.py` also starts a retry worker; failures retry up to three attempts with a minimum 60-second interval. Check delivery in Brevo’s transactional logs. Concurrent workers claim deliveries atomically to avoid normal duplicate sends. If a process dies during SMTP delivery, a `sending` item requires review against the provider log before requeueing, because SMTP cannot guarantee exactly-once delivery after an ambiguous failure.

| Recipient | Class created | Class started | Classroom access |
| --- | --- | --- | --- |
| Same department, intake and semester | Email + in-app invitation | Email + in-app invitation | Teacher admission required |
| Same department, other semester | In-app broadcast only | No new notification | No access; broadcast has no join link |
| Other department | None | None | No access |

An email link using localhost opens the recipient's own computer. Set `PUBLIC_BASE_URL` to your actual HTTPS classroom address before sending invitations to other computers.

## Run a class

1. Register a teacher with the department key. Set private MCA_TEACHER_KEY and MBA_TEACHER_KEY values in .env. Both roles verify their email before registration. Teacher registration has neither a photograph nor a semester field.
2. Choose a semester capsule, create a subject, and schedule a class. Each department has four semesters.
3. Register students with their correct department, semester, and one clear front-facing photograph. New photographs are validated by the same detector used during class.
4. The teacher opens the class. Check the camera preview and speak to see the microphone meter. Device settings include camera/mic selection, retry, and speaker test.
5. Click **Start class**. Students click **Ask to join**. The teacher admits or declines each request in People.
6. A five-second identity match plus passive motion evidence verifies identity. Final attendance is calculated when the class ends. See ROUND2.md.
7. Open Whiteboard. Teachers can select a student or choose **Allow everyone**. Mouse and touch use the same permission as Air pen.
8. Use **End for all** to close the class for everyone. Leaving alone does not end the class.

## Camera, microphone, and fallback

Camera and microphone permissions are requested separately: a denied camera does not prevent microphone capture. Settings can retry devices without rejoining. Audio/video states are shared with the room. If a browser blocks playback, select **Enable sound**. Use headphones when testing nearby devices.

The default launcher starts a central LiveKit SFU. Everyone starts in grid view and can switch to speaker view. The existing browser capture supplies camera and microphone tracks to the hub. Django handles admission and the whiteboard.

Compatibility mode also runs automatically after a hub failure when RELAY_ENABLED=1. For legacy operation set GGAZE_MEDIA=legacy with no LIVEKIT_URL.

Standard mode uses WebRTC with collision-safe negotiation, stable remote audio/video streams, and configurable STUN/TURN. If peer connection fails or WebRTC is unavailable, an admitted participant requests Compatibility mode and the teacher's browser switches the room. The teacher can also select **Settings → Connection mode → Compatibility** manually.

Compatibility mode does not use WebRTC. It sends approximately 5 JPEG video frames/second and 16 kHz mono PCM audio through the authenticated classroom WebSocket. It is a lower-quality fallback for small demonstrations, with higher server bandwidth and latency. It still requires camera/microphone permission and a working server/WebSocket connection. It is not a substitute for large-classroom SFU infrastructure. All participants switch together; do not use Compatibility if you require full-motion video.

## Air pen

Choose an admitted student and select Allow student or Disable student. Allow everyone and Disable everyone reset individual overrides. New admissions inherit the class-wide choice. Giving access opens the student board. Revocation stops tracking and keeps the board visible.

With your camera on, choose Air pen to track without drawing. Press D or tap Draw to draw with the index finger. Pinch your thumb and index to lift the pen. Press K to pause. Press E or tap Erase to erase with index and middle fingers. Repeat a tool to pause. Camera off releases the track. After camera on, start Air pen again manually. Closing the board stops tracking.

## Face verification and attendance

The default cosine threshold is 0.55. The browser attempts samples every 500 ms while a check is pending, with only one request in flight. Gaps above two seconds, unusable images and mismatches restart the window. A teacher can review attendance in the completed class register.

Reference photos are private filesystem files and have no public media route. Frames are processed in memory, not stored. Hand inference happens in the browser; ordinary participant video is transmitted as part of the call. Obtain participant consent and define photo retention/deletion rules before using real student photos. This recognizer has no liveness or anti-spoofing guarantee: a photograph/replay can be accepted. Test actual students, lighting, and devices before relying on the attendance results; a small fixture test is not a biometric accuracy benchmark.

## Hosting beyond one computer

- Camera and microphone access require a secure context: localhost is allowed locally; other computers need a trusted HTTPS address. An HTTP LAN IP is not sufficient.
- Set `DEBUG=0`, a random `SECRET_KEY`, new teacher keys, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and the public HTTPS URL.
- For legacy mode configure authenticated TURN in `ICE_SERVERS` for reliable cross-network WebRTC. Compatibility provides a separate fallback path.
- Use Redis Channels for multiple server processes. The default in-memory layer supports one process only.
- Deploy `config.asgi:application` with Daphne behind an HTTPS reverse proxy with WebSocket forwarding. Run `collectstatic`, serve collected static assets, and never publicly serve `media/references/`.
- Supervise `python manage.py send_notifications --watch` separately in production. `run.py` is for local development.
- Load-test the SFU, recognition service and Django database with actual devices before deployment.

## Tests

```bash
source .venv/bin/activate
python -m django --version
python manage.py check
python manage.py test
# Optional real-model tests require licensed weights and two public test photos.
python scripts/download_test_fixtures.py /tmp/gaze-fixtures
python scripts/frame_portraits.py /tmp/gaze-fixtures /tmp/gaze-framed
GAZE_VISION_FIXTURES=/tmp/gaze-framed python manage.py test
```

Optional browser tests (Node and a supported Chromium installation required):

```bash
npm install
npx playwright install chromium
GAZE_VISION_FIXTURES=/tmp/gaze-fixtures python scripts/browser_smoke.py
```

Set `CHROME_PATH` if using a custom Chromium executable. Browser tests create a disposable project/database, use test media and local email only, and do not touch your accounts. See `TEST_RESULTS.md` for executed checks and the remaining real-device acceptance steps.

## Code map

- `classroom/vision.py`: face detection, embeddings, reference validation.
- `classroom/views.py`: role gates, admission, face endpoint, reporting.
- `classroom/consumers.py`: signaling, compatibility relay, board authorization.
- `classroom/services.py`: automatic email queue and delivery.
- `static/meeting.js`: meeting, device controls, WebRTC, face capture, shared board.
- `static/air-draw.js`: hand landmarks, exclusive drawing and erasing modes, calibration and pointer tracking.
- `static/relay.js`, `pcm-worklet.js`: non-WebRTC video/audio fallback.
- `models/`, `static/models/`, `static/vendor/`: bundled models and runtime.
- `ASSET_CHECKSUMS.json`, `THIRD_PARTY_NOTICES.md`: integrity and attribution.
