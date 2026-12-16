# Round 9 — Direct signup (requested change)

Based on Round 8. Teacher and student registration now opens the original direct form, without email OTP. Teacher department key, duplicate email checks, password validation, optional institutional domain restriction and student face-photo validation remain. Successful signup logs in automatically. Password recovery still requires email OTP. Email ownership is no longer established at signup; a mistyped or claimed email can prevent recovery or registration by its owner.

Admission number and intake year are removed from signup only. Existing database columns and records remain unchanged. New students have a null admission number and the existing semester-based automatic intake year. Existing report columns and cohort routing remain. No migration or new dependency. LiveKit and other classroom modules unchanged.

Changed files: classroom/accounts.py, classroom/forms.py, classroom/test_accounts.py, README.md. Tests updated for direct signup, teacher key, domain restriction, and recovery expiry/resend. Python syntax validation passed. Django runtime tests not executed: Django unavailable and package download failed due to DNS/network restrictions. Run `python manage.py test classroom.test_accounts -v2` and `python manage.py test classroom -v2` before acceptance. No real email sent.

Upgrade: stop server, back up working directory, overlay source files, preserve .env, db.sqlite3, media and virtual environment. Run manage.py check and tests, then python run.py. No database migration required for this change.
