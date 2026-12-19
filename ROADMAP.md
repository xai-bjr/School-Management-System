# Roadmap

## Local feature checklist

Progress is calculated by counting the 27 listed feature milestones equally. It does not measure security or production readiness.

### Implemented — 22 / 27
- [x] Desktop student dashboard and grade analytics
- [x] Student create, edit, delete
- [x] Student search, course filtering, and sortable columns
- [x] CSV import/export, validation, formula mitigation, and pre-import backup
- [x] First-run administrator setup without a shared default password
- [x] Staff/admin roles and final-administrator safeguards
- [x] Current-password-verified self-service password change
- [x] Account activity log and operational audit events
- [x] Attendance register with date/status validation and per-student daily upsert
- [x] Attendance summaries included in student reports
- [x] Weekly timetable with teacher, room, and class overlap detection
- [x] Fee invoice creation and unique invoice references
- [x] Manual payment ledger with partial settlement and overpayment guard
- [x] Outstanding and overdue fee summaries
- [x] Exam creation with course/date uniqueness
- [x] Exam marks entry, maximum-mark validation, and result percentages
- [x] PDF report cards combining exam, attendance, and fee information
- [x] Internal staff notices with recipient targeting and read state
- [x] Versioned SQLite operations database with foreign keys, constraints, WAL, and transactions
- [x] Administrator database backup and validated restore
- [x] Integrated School Operations desktop console, including finance, backup, and audit views
- [x] Python unit tests and Python 3.10–3.13 CI

### Remaining feature areas — 5
- [ ] Unified encrypted database migration for account, student, and operations data
- [ ] Multi-factor authentication and administrator-assisted account recovery
- [ ] Parent/student portal with guardian-specific access
- [ ] Outbound email/SMS and online payment/bank integrations
- [ ] Multi-campus support and branch-level data isolation

## Release gates — required before production use

These are not counted in the feature percentage above:
- [ ] Scrub previously exposed CSV records from all Git history, tags, and branches; review forks and cached copies
- [ ] Independent security review and privacy impact assessment
- [ ] Encryption at rest, secrets handling, and role/branch access-control review
- [ ] Accessibility review, including keyboard-only and screen-reader tests
- [ ] Real-school user acceptance testing on supported Windows/Linux machines
- [ ] Backup/restore drills and documented recovery procedures
- [ ] Legal/privacy review for the student-data jurisdiction and retention policy

## Explicit limitations

The operations SQLite database is local and unencrypted. It complements, rather than replaces, the CSV account/student stores. Notices are in-app only. Payments are manually entered and do not connect to a bank or payment processor. The automated CI tests data logic and compilation; it is not a full GUI, privacy, penetration, or school-deployment certification.
