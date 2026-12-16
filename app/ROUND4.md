# Round 4 • accounts

Stop the server, back up the entire project and merge this cumulative source into the working folder. Preserve .env, db.sqlite3, .venv, media and the existing permitted face models. Keep those private files outside source control. If upgrading from before Round 3, also read ROUND3.md about historical roster estimates.

Configure private department codes in .env using MCA_TEACHER_KEY and MBA_TEACHER_KEY. There are no built-in teacher codes. Replace any old sample values before use. An empty key disables new teacher registration for that department. Existing users still sign in normally.

New student accounts require a unique admission number. Leading zeros are retained and letters are uppercased. Existing accounts keep a blank number. Usernames remain the sign-in identifier. Only teacher registers and reports display admission numbers. The app checks uniqueness but has no link to the college registrar.

If desired, set RESTRICT_STUDENT_EMAIL=1 and ALLOWED_STUDENT_DOMAINS=chintech.ac.in in .env. The latter accepts comma-separated exact domains. With restrictions disabled, any verified email is allowed.

Both roles verify email before completing signup. Forgot password uses a separate code. Use the same browser for the entire process. Codes expire in five minutes, with five attempts and a 60-second resend cooldown. Complete the form within 15 minutes after verification. Resetting the password invalidates existing Django login sessions.

For local development only, DEBUG=1 and EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend print email including codes in your private server terminal. Do not publish that console or its logs. Use a working SMTP backend for actual delivery. Check Brevo's sending-IP authorization before relying on it. No external email was sent during testing.

Run inside the updated project

    source .venv/bin/activate
    python manage.py migrate
    python manage.py check
    python run.py

Run all migrations through 0011_schedule_updates. The normal python run.py launcher starts both Django and the mail worker. With a separate development server, also run python manage.py send_notifications --watch in the same virtual environment.

## Scheduling

The owning teacher can rename a subject, edit a scheduled class or cancel it. The scheduling form supports the class title, local date and time, and minimum connected percentage. Changes are reflected on dashboards immediately or on their next refresh.

The initial invitation becomes eligible three minutes after scheduling. Early edits keep the same deadline. The worker checks approximately every five seconds and uses the latest details. A stopped worker catches up on restart. Existing classes from older versions do not receive duplicate initial invitations.

Later time changes send a rescheduling notice. Other class edits send a class update. Saving an unchanged form does not trigger a new email. Renaming a subject alone sends no extra messages. Starting early suppresses the pending invitation and sends the live notice. Cancelling a scheduled class sends a cancellation notice even during the first three minutes. There is no meeting link in that message. Removing a subject cancels its scheduled classes and preserves the records needed to deliver those notices.

Only students in the matching department, intake and semester receive class emails. No ten-minute reminder is included. Already submitted mail cannot be withdrawn. SMTP provider acceptance and inbox delivery depend on the local configuration.

Run python manage.py test classroom for the Django tests. The timing tests simulate elapsed time. The SMTP test uses a local mail sink. To run the scheduling browser scenario with Playwright and Chromium installed, use CHROME_PATH=/usr/bin/chromium GAZE_BROWSER_SCRIPT=beta_scenarios.cjs python scripts/browser_smoke.py.
