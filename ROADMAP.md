# Roadmap

## Current baseline
- [x] Desktop student dashboard and CSV-backed storage
- [x] Student create, edit, delete, search, filter, and sorting
- [x] CSV import/export, validation, and import backup
- [x] Staff/admin roles and local activity log
- [x] First-run administrator creation without a shared default password
- [x] Last-administrator safeguards in the data layer
- [x] Automated data-layer tests and GitHub Actions CI
- [x] Local data files ignored by Git and removed from the current branch

## Not yet production-ready
- [ ] Scrub earlier local CSV files from all Git history, tags, and branches; review forks and caches
- [ ] Independent security review and privacy impact assessment
- [ ] Encrypted database with migrations, integrity constraints, concurrency control, and role-based audit controls
- [ ] Secure password change/reset and multi-factor authentication
- [ ] Attendance and timetable workflows
- [ ] Fees, invoices, and payment reconciliation
- [ ] Exams, report cards, and PDF exports
- [ ] Parent/student portal and notifications
- [ ] Multi-branch school support and deployment hardening
- [ ] Accessibility, backup recovery, and real-world user acceptance testing
