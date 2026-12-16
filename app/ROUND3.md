# G-Gaze Round 3

This cumulative release includes Rounds 1 and 2. No administrator account or manual batch creation is required.

## Upgrade

Finish active classes and stop the working server with Ctrl+C. Back up the complete folder including hidden files. Extract this ZIP separately. Merge the contents of its g_gaze folder into your working project, retaining .env, db.sqlite3, media, .venv and your existing permitted face models. Check that you are in the folder containing manage.py before running

    source .venv/bin/activate
    python manage.py migrate
    python manage.py check
    python run.py

Use Ctrl+Shift+R to reload both browsers. To undo the upgrade, stop the server and restore the whole backup, including the database. Migration 0008 reconstructs historical rosters and is forward-only.

## Academic years

The intake is the year of admission. Two semesters per year are assumed. For new students the default is the local calendar year for semesters 1 and 2, and the previous year for semesters 3 and 4. A student can supply the actual admission year at signup, especially for a semester spanning January. The year is saved and does not roll over when January arrives. Semester promotion is separate and is not scheduled automatically. Academic term dates and promotion criteria were not provided.

Semester pages show the default intake and automatically discover other years from registered students and existing subjects. Select the appropriate year before adding a subject. A matching name in another year is independent. Reusing an archived name in the same year restores that subject. Only the owner can manage its classes. Semester reports cover the corresponding department, year and semester.

Earlier versions did not store admission years or original rosters. Migration estimates each student's year from their account creation date and stored semester. Each subject uses its earliest scheduled class's start or schedule date and semester, falling back to today's date when empty. Old classes use account registration relative to class start, with scheduled time as fallback. Existing attendance records are retained. Check historical intakes and reports before relying on them, particularly for late account creation, January transitions and previously mixed groups.

## Attendance and departures

Starting a class saves the eligible student list. Later registrants can request admission for learning only. They do not undergo attendance checks, get a personal mark or enter the denominator for that class. They become eligible for the next class in their intake. Class history and reports use saved rosters.

Leave temporarily keeps students connected. Use the subject's Rejoin classroom link within 30 minutes. End class for everyone closes entry and finalizes attendance. If the teacher never returns, expiry uses the last host contact as the effective end. After a successful return the class is continuous, including the temporary absence. The normal run.py worker checks for expiry every five seconds. Authenticated page requests also check it. Host heartbeat runs every 20 seconds.

## Repeating checks

    python manage.py test classroom
    CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=round3.cjs python scripts/browser_smoke.py

The browser test requires Playwright and uses disposable accounts and simulated devices. The optional real-photo test uses the fixture settings described in ROUND2.md. The timeout test uses controlled times.
