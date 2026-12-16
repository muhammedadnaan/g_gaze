# Round 12 — Complete cumulative release
Built from Round 9 plus Round 11 cumulative patch (includes Round 10 Air Pen).
New classes: fixed server-side 60% minimum connected time and valid face verification.
Schedule/edit forms expose title and time only. Existing thresholds remain unchanged.
Scheduling and editing instructions now say 10 seconds; scheduling explains the fixed rule.
Manual approval, roster eligibility, 15-second heartbeat tolerance and previous media recovery retained.
No new migrations. Private .env, database, reference photos, caches and virtual environments excluded.
Upgrade: stop server, back up existing project, copy source over existing project or migrate private data into a fresh extraction. Do not replace existing .env or database.
Tests executed: 52 Python files parsed; five Node suites passed (gesture_alpha, quality, rapid_air, air_recovery, air_keyboard).
Django not installed here; new historical-threshold regression test and full Django suite not executed. Physical camera/network tests pending. Node emitted module-type warnings and expected synthetic worker failure.
