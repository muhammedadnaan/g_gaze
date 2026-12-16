# Round 5 upgrade

Back up the working installation before merging the g_gaze folder. Preserve .env, db.sqlite3, media, .venv and your existing model installation. Round 5 adds no schema changes to Round 4. For older installations, also read ROUND3.md and ROUND4.md. From the updated folder run

    source .venv/bin/activate
    python manage.py migrate
    python manage.py check
    python run.py

Refresh open browser tabs after restarting.

The scheduler rejects a second scheduled or live class with the same subject, case-insensitive title and start time. A different class for the same teacher at the same time triggers a warning. Planned end times are not stored, so other overlaps cannot be inferred. Cancelling a class frees its slot.

The teacher register uses two decimal places. A percentage that would round up to the required minimum while falling short is labeled below that minimum. The attendance decision uses connected time at microsecond precision.

Automatic attendance requires a successful verification sample within the effective session, inclusive of its endpoints. A missing timestamp requires review. If the teacher never returns, the cutoff is the last host contact. Manual approvals remain possible with a reason. Previous marks and duplicate classes are not automatically changed.
