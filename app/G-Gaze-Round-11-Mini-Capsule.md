# Round 11 — attendance repair (alpha)
Cumulative source-only patch including Round 10 Air Pen. Apply from directory containing manage.py.
New classes use server-side 60%; existing scheduled and completed thresholds retained.
Explicit media pause closes interval at last confirmed heartbeat; resume opens new interval.
Hub students start credit only after client reports connected. Muting devices or minimizing alone does not pause.
Unknown silent gaps retain 15-second tolerance; no server-side LiveKit presence verification.
Report numerator intersects frozen roster; completed archived classes remain included.
Invitation UI text matches uploaded 10-second delay.
No migrations; no database or environment files included.
Tests executed: isolated duration (5 cases), threshold (2), Python and JS syntax.
Django unavailable here; run python manage.py test classroom -v2. Real media disconnect/sleep tests pending.
Back up project before applying. Do not apply during live class.
