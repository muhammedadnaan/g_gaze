# Round 8 — LiveKit classroom hub

The requested 10–30 participant design uses a self-hosted selective forwarding unit (SFU). Each browser publishes its existing microphone and camera to LiveKit. A teacher starts in the grid. Students start with their own preview, the teacher and a remote active speaker. Show grid and Speaker view switch the layout. All remote microphones remain subscribed. Video subscriptions follow the view, with adaptive stream sizing, simulcast and dynacast. The hub serves media only. Django retains admission, shared drawing, class state, identity verification, reports and notifications.

## Update and run on Ubuntu

1. Stop the old installation and back it up. Extract the new source separately. Preserve .env, db.sqlite3, media/, .venv/ and private model files. Update the application and browser files together. There is no migration from Round 7.
2. From the folder with manage.py, activate your environment and install the updated requirements. PyJWT is new.

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python run.py
```

3. Open http://127.0.0.1:8000/ and hard-refresh old tabs. Check for “Media hub” after admission. Ctrl+C stops the managed services. To recover from a lost hub connection use Settings → Reconnect meeting.

The launcher uses livekit-server on PATH when installed. Otherwise, on x86-64 Linux it downloads the official LiveKit Server 1.14.0 release from GitHub once, verifies the pinned SHA-256 and caches the executable under the user cache directory. Other platforms require a compatible livekit-server on PATH. The bundled LiveKit browser SDK is version 2.26.3. Node is only needed for browser tests.

The launcher generates temporary private credentials. Keep ports 7880 TCP, 7881 TCP and 7882 UDP available. These defaults are for a single computer using multiple browser profiles. The startup command also starts Django and its notification and expiry worker. Running manage.py runserver alone does not start the hub or worker. For explicit legacy mode, leave LIVEKIT_URL unset and set GGAZE_MEDIA=legacy. Legacy mesh and JPEG/PCM compatibility mode remain available there. Hub clients never silently switch the entire classroom back to mesh.

## Different physical devices

The managed hub binds to loopback. A student's localhost points to that student's own device. Changing the Django bind address alone cannot expose a working classroom. For multiple computers, operate a separate self-hosted LiveKit server with trusted HTTPS/WSS, reachable media ports and TURN for restrictive networks. Use a private API key and a random secret of at least 32 bytes. Configure this on the SFU before starting any classes:

```yaml
room:
  auto_create: false
```

Set LIVEKIT_URL to its browser-facing wss:// address, LIVEKIT_API_URL to its server API https:// origin, and LIVEKIT_API_KEY and LIVEKIT_API_SECRET in Django's private .env. Never distribute that file. The launcher then uses the existing hub. Put Django behind HTTPS with WebSocket forwarding, correct host and CSRF settings, and a reachable PUBLIC_BASE_URL. Test with consenting participants before use. No public server, DNS or TURN service was deployed in this release.

## Admission and room closure

The teacher or an admitted student must complete the authenticated classroom socket handshake. Django creates the corresponding room and privately returns a 60-second join credential for the assigned peer ID, room, camera and microphone. Participant tokens cannot manage or create rooms. The lifetime controls initial connection. It does not terminate an active session. Temporary teacher departure leaves the class live. End for all and abandoned-class expiry delete the media room. The worker retries cleanup for ended rooms every 30 seconds if deletion fails. Keep automatic room creation disabled so an old token cannot reopen a deleted room.

## Evidence and limits

- The Django suite passed 78 tests with real-model fixtures enabled. Checks include admission before media credentials, room-scoped grants and end cleanup. Existing model limitations remain. The media server does not speed up serialized recognition inference.
- Three logged-in Chromium sessions with synthetic devices received hub video and audio. Teacher focus, grid selection, drawing, revocation, camera restart and class closure passed. One six-second sample on a teacher tile recorded 52 remote frame callbacks, median 169 ms and 95th percentile 257 ms from estimated capture to expected display. A repeat recorded 23 callbacks, median 257 ms and 95th percentile 384 ms. Frame delivery varied substantially. This is a browser estimate on one cloud computer. The older relay used different instrumentation. Avoid direct percentage comparisons. Favicon requests returned 404, and teardown logged closed data channels and a denied request. The pages completed without uncaught exceptions.
- A separate native SDK smoke test connected 30 local participants. One publisher sent synthetic 320×180 video and audio. All 29 receivers decoded at least one frame of each. Room deletion disconnected the participants. The SFU refused an unexpired old token after deletion.
- Still unverified are 30 simultaneous camera publishers, sustained load, physical microphones and webcams, cross-network delay, TURN and simultaneous face recognition. Test those separately. The 30-client check measures basic delivery, not capacity for a full live class.

## Repeat locally

Stop any existing managed hub before running these checks. Use the licensed fixture setup from the README for Django. For the browser check install the optional Playwright dependencies. It uses a disposable database and starts the launcher. The native test requires the optional livekit Python package in a test environment. It does not use student data.

```bash
GAZE_VISION_FIXTURES=/tmp/gaze-framed python manage.py test -v2
unset GAZE_VISION_FIXTURES
CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=hub.cjs python scripts/browser_smoke.py
python -m pip install livekit==1.3.0
python scripts/hub_load.py 30
```

If the native client reports an HTTP proxy error for 127.0.0.1, configure the local test process to connect directly to loopback.
