# G-Gaze implementation

The Django/Channels ASGI server owns users, department/semester authorization, sessions, admissions, attendance, notifications, and persisted strokes. Browser clients never choose their signaling identity: the server assigns a connection ID and attaches the authenticated account to every event.

## Media lifecycle

The default run.py path uses LiveKit. Django issues a private room grant on the authorized meeting socket after admission. The random connection ID maps SFU publications to the existing classroom tiles. The client publishes its existing devices. Adaptive streaming and dynacast manage remote layers. Django remains authoritative for the board, admission and attendance. See ROUND8.md for startup and room cleanup.

### Legacy transport

A prejoin MediaStream contains independently acquired camera and microphone tracks. It moves into the live grid after teacher start/admission. Device changes replace outgoing tracks. Each WebRTC peer has perfect-negotiation state, candidate buffering, a stable remote MediaStream, and a connection-failure timer. Signaling is room-scoped and requires an active, admitted session.

If WebRTC is unavailable or fails, the host switches the entire session to relay mode. Peer connections close. Browser canvas JPEGs and AudioWorklet PCM chunks travel over the same authenticated WebSocket, with message-size and sender-rate limits. Recipients decode video images and schedule WebAudio buffers with bounded jitter buffering. No media is persisted by this relay. HTTPS/WSS protects transport; this fallback is not end-to-end encryption against the server.

## Identity and attendance

An admitted student sends a camera JPEG to the CSRF-protected face endpoint. Authorization is checked before inference and again within the attendance transaction. The buffalo_l prototype checks a single clear face and returns its normalized embedding. Only that authenticated student's reference embedding is compared. Five seconds of matching samples plus passive motion evidence verify identity. Class finalization also checks eligibility and connected duration before saving a face-duration mark. Diagnostic state is stored separately in IdentityCheck and exposed only to the teacher. A per-account/class request throttle avoids redundant inference; reference features are cached with file modification time/size keys.

## Drawing

Hand Landmarker runs in the browser at a throttled rate; inference is synchronous and can reduce frame rate on low-end devices. World-landmark joint angles classify index-only drawing and two-finger erasing. D and E select mutually exclusive tools. Coordinates mirror the local preview, are smoothed, and discontinuous jumps lift the pen. Pointer/touch and hand input share the same normalized stroke path. Strokes carry client UUIDs and board versions. The server validates ranges, color, width, admission, teacher drawing state, and clear version, then persists and broadcasts. Duplicate segments are ignored. Clear advances the board version so delayed old segments cannot repopulate it.

## Notifications

Notification and EmailDelivery rows are created inside the class transaction. After commit, a single-thread mail dispatcher sends them; a separate worker handles queued/failed retries. Claiming a delivery is an atomic status update. SMTP responses set sent/failed; console output is simulated. Teacher reports expose errors and retry actions only for their own deliveries. This is durable queued delivery with normal duplicate prevention, not exactly-once SMTP delivery through crashes.

## Role boundaries

Teacher registration omits photo and semester. Student registration requires both and validates the photograph. Teacher pages, lifecycle changes, admission, drawing enable/clear, mode selection, and reports are checked server-side. Students can enter only their own department/semester classes and cannot access attendance endpoints for reports. Same-department other-semester broadcasts contain no join link and confer no extra access. Subject-specific reports belong to the owner; aggregate semester reports span the teacher's department as required by the project capsule.
