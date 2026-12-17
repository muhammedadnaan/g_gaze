# Round 15 — tested incremental Air Pen update
Base: supplied Round 14 archive, integrity checked.
Changes: stronger motion-adaptive filter; worker capture width adapts between 320 and 480 pixels (never upscales); stale frames remain rejected at 200 ms; fallback after six consecutive stale frames rather than three; short missed detection tolerance 180 ms, with recovery limited by time and displacement; cache-busted imports.
Fresh Node tests: nine suites passed (eight existing plus round15_precision). Synthetic mean horizontal errors at 15/30/60 FPS: 4.73/7.61/10.33 pixels; previous 5.86/9.24/12.27 as reported in earlier review, not independently rerun here.
Python syntax: all files parsed. Django runtime, browser, physical camera, network latency and cross-device tests not performed.
Not implemented: automatic calibration, multi-hand identity locking, curve interpolation, direct-path adaptive resolution. Existing straight-segment renderer and batching retained to avoid untested changes to shared board protocol. This is an incremental release, not full completion of the proposed scope.
No database migrations or backend changes. Keep old .env and database backed up; do not run both servers on same ports.
