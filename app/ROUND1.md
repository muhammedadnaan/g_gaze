# Round 1 update

Stop the active classroom server with Ctrl+C. Back up the entire existing project folder, including hidden files. Extract this archive into a separate folder and copy its g_gaze contents over the existing g_gaze directory. Keep the existing .env, db.sqlite3, media and .venv. The archive excludes those files. Do not replace the original folder wholesale.

In the updated project folder run

    source .venv/bin/activate
    python manage.py migrate
    python run.py

Migration 0006 stores individual permissions for each session. Refresh teacher and student pages with Ctrl+Shift+R. Open the whiteboard to manage access. See README.md for controls.

To repeat the simulated classroom test with Playwright available and Chromium installed, run

    CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=round1.cjs python scripts/browser_smoke.py

The test uses a fresh database and generated accounts. It checks worker inference on simulated frames, controlled landmarks for drawing, permissions and camera release. Physical hand accuracy, direction, device performance and separate-network video still require real-device validation. Older test notes describe previous releases.
