# Changelog

## Unreleased — security and reliability hardening

- Replaced the fixed built-in administrator account with first-run administrator setup.
- Prevented initial-admin bootstrap when an account file already exists.
- Added store-level protection against removing or demoting the final administrator.
- Removed fake sample student records from first-run storage.
- Added owner-only local data permissions where supported and unique atomic-write temporary files.
- Hardened mark validation against NaN and infinity and CSV formula neutralisation.
- Added standard-library unit tests and GitHub Actions CI.
- Removed tracked local data CSV files from the current branch and added data-directory ignore rules.
- Documented the historical Git exposure and the need to rotate credentials and scrub public history.


## School operations milestone

- Added a local SQLite operations database for attendance, timetables, invoices, payments, examinations, report data, notices, and audit events.
- Added overlapping timetable checks for teacher, room, and class bookings.
- Added invoice balances, manual partial payments, and overpayment protection.
- Added exam marks validation and PDF report-card export.
- Added an integrated desktop operations console, administrator audit view, and SQLite backup/restore controls.
- Added current-password-verified self-service password changes.
- Expanded CI to compile and test the new operations modules across Python 3.10–3.13.
