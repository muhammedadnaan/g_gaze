# G-Gaze Round 2

This full source package includes Round 1. Stop your existing server and back up the entire current project before upgrading. Finish any live classes first. Older completed records are retained. Existing sessions have no historical connection traces, so their prior participation cannot be reconstructed.

Extract separately. Copy the contents of the new g_gaze directory into your backed-up working project, keeping your own .env, db.sqlite3, media and .venv. Do not replace the entire working directory. From that project folder run

    source .venv/bin/activate
    python manage.py migrate
    python manage.py check
    python manage.py diagnose
    python run.py

Refresh both browsers with Ctrl+Shift+R. Use the existing permitted buffalo_l model installation. Detection and recognition require det_10g.onnx and w600k_r50.onnx. Optional 2d106det.onnx adds eye landmarks. Without it, natural head motion is used. Weights and private files are excluded.

## Policy and controls

* Teachers set 1–100% when scheduling. Default 60%. The denominator runs from actual start to end. The numerator includes admitted connected time before and after verification, including camera-off time. Multiple open tabs count once. A five-second heartbeat estimates connection time. Gaps longer than 15 seconds are excluded, including possible background-tab throttling. An abandoned session can include the existing 30-minute host timeout.
* No challenge prompts. A matched face for five seconds must also show a sampled blink or sustained change in eye-relative nose position. Verification stops attendance uploads. Technical failures and still faces can remain pending. This is experimental motion evidence. It cannot guarantee a live participant or measure attention. Sparse sampling can miss blinks. A recording or moving photograph may pass. Slow processing can still interrupt the match window. Obtain informed consent and offer review.
* When a teacher ends class, only verified students meeting the threshold are marked automatically. Semester reports count ended sessions. For an admitted student needing correction, open the completed class register and choose Approve manually. A required reason, teacher and timestamp are stored. This overrides both criteria. Students see only their personal result. Review absences before using them for grading.
* Settings → Outgoing video offers Auto and four manual targets. Auto uses the weakest connected peer's available bitrate, packet loss, round-trip time and browser quality limitations. WebRTC targets depend on real network and camera capability. Compatibility mode remains limited to approximately 5.6 fps at up to 480 pixels wide. A TURN service is not included.

## Validation

Ran 45 Django tests with the official research models and closer-framed public fixture, including rejection of a static sequence, synthetic matching with movement, timing, duration, access and approval checks. The original astronaut photo requires a closer framing for the minimum face size. Used the first 320 rows and columns 65 through 384 resized to 512 square. Used synthetic landmarks for blink logic. Tested the adaptive policy with simulated network statistics. Ran focused Chromium classroom scripts with simulated media. No human accuracy, physical camera or multi-network throughput guarantee. Earlier test notes describe previous releases.

    python manage.py test classroom
    node scripts/quality.mjs
    CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=round1.cjs python scripts/browser_smoke.py
    CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=round2.cjs python scripts/browser_smoke.py

The real photo test requires GAZE_VISION_FIXTURES. Without fixtures it skips. Scripts use disposable accounts and local test servers.
