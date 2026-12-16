# G-Gaze Round 10 Air Pen hotfix (alpha)
Apply over Round 9 project root (the directory containing manage.py).
Back up the five replaced source files first. No database, .env, email or account files are included.
D/E now open the board and start tracking if joined, camera enabled and authorized. D/E toggle their respective modes; K pauses. Visible Air Pen entry starts tracking without selecting a tool. Worker retained; direct CPU MediaPipe fallback on worker errors, 15s startup timeout or three slow results. Direct tracker gap 350ms, worker gap 200ms. Browser cache versions bumped.
Executed Node syntax checks and four synthetic test scripts: rapid_air, gesture_alpha, air_recovery, air_keyboard. No actual browser/camera or Django integration test executed. Direct fallback can increase UI CPU load. Exact original runtime failure not reproduced.
Run from project root:
node --experimental-default-type=module scripts/air_recovery.mjs
node --experimental-default-type=module scripts/air_keyboard.mjs
node --experimental-default-type=module scripts/rapid_air.mjs
node --experimental-default-type=module scripts/gesture_alpha.mjs
python manage.py test classroom -v2
Restart python run.py and hard reload browser. Verify teacher drawing, erasing, pause, camera off, student permission grant/revoke, shared strokes and AV.
