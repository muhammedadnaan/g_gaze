# Round 13 — Safe Air Pen switching
Base: user-uploaded Round 12 complete archive. All existing source retained except targeted Air Pen, keyboard, cache-version and test changes.
D/E toggle; switching sets mode to null before flushing the old stroke, resetting tracking and clearing overlay. Revision invalidates obsolete worker replies. K explicitly resets even in neutral mode; repeated keydown and input guards retained. No artificial delay.
No schema or attendance policy changes. Existing 60% rule for new classes, historical thresholds, 10-second invitations, direct signup, password recovery, LiveKit, roster reports and manual approval retained.
Executed: 52 Python AST syntax checks; six Node suites (gesture_alpha, quality, rapid_air, air_recovery, air_keyboard, air_transition); ten isolated attendance assertions using extracted source functions. All passed. Node module-type warning and synthetic worker failure expected.
Not executed: Django integration suite (Django unavailable), browser/webcam, physical network, real SMTP. Browser-reported media presence is not independently verified by server. No claim of full functional certification.
Upgrade: back up private data and existing project; extract into new directory, migrate private .env/database/media as appropriate, install requirements, run Django checks and regression suite before use. No new migrations introduced.
