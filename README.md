# 🎓 EduDash — Student Management System

EduDash is a Python desktop application for maintaining a student register and running day-to-day school workflows. The desktop UI uses CustomTkinter. The existing account and student register remains CSV-backed; attendance, timetable, finance, examinations, notices, and their audit records use a separate local SQLite operations database.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-Apache%202.0-blue)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

> **Security notice:** earlier public commits included local CSV data and a fixed administrator bootstrap credential. The current branch removes those CSV files from the active tree and no longer creates a shared default account, but deleting files from the latest revision does **not** erase earlier Git history. Treat the previously committed data and credentials as exposed. Rotate reused credentials and scrub/recreate public Git history before redistributing the project. Do not use this project with real student records until historical exposure, security, privacy, and deployment gaps have been addressed.

## Current scope

The project has completed **22 of 27 listed local-feature milestones (about 81%)**. This is an equally weighted checklist of implemented features, not a production-readiness rating. The five remaining feature areas are the unified encrypted database migration, MFA/account recovery, parent/student portal and outbound notifications, payment/bank integrations, and multi-campus support.

## Implemented features

- First-run administrator setup with no built-in username/password.
- Staff self-registration, administrator/staff roles, and protection of the final administrator.
- Current-password-verified password change with a 12-character minimum.
- Student dashboard: totals, averages, pass rate, top performer, grade distribution, and course averages.
- Student create/edit/delete, search, course filter, and sortable columns.
- CSV import/export, row validation, duplicate handling, import backups, and formula-injection mitigation.
- Activity history for account actions and a separate operational audit log.
- Attendance register with Present, Absent, Late, and Excused statuses; one editable record per student/day.
- Weekly timetable with overlap checks for teacher, room, and class.
- Fee invoices with due dates and unique invoice references.
- Manual payment ledger, partial payments, outstanding/overdue balances, and overpayment rejection.
- Examination setup, marks entry, result validation, and percentages.
- PDF report cards combining examination results, attendance, and fee balances.
- Internal notices targeted to all staff or a specific username, with read state.
- Local SQLite operations database using schema versioning, transactions, foreign keys, CHECK constraints, WAL, and audit events.
- Administrator database backup/restore with integrity and schema validation.
- Integrated School Operations console in the desktop application.
- Automated tests and GitHub Actions CI for Python 3.10–3.13.

## Requirements

- Python 3.10 or newer.
- Tk support for the desktop GUI. On Debian/Ubuntu, install it with sudo apt install python3-tk.
- Dependencies from requirements.txt (CustomTkinter and ReportLab).

## Install and run

~~~bash
git clone https://github.com/xai-bjr/School-Management-System.git
cd School-Management-System
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
# source .venv/bin/activate

python -m pip install -r requirements.txt
python "Student Managment System/StudentMangmentSystem002.py"
~~~

On a clean installation, create the administrator account in the first-run setup screen. Use a unique password of at least 12 characters, containing letters and digits. Staff accounts can be created from the Sign Up tab after an administrator exists. No default login is supplied.

## School Operations

Open **School Operations** in the desktop sidebar:

| Area | What it does |
|---|---|
| Attendance | Daily attendance entries, edits, and student attendance summaries |
| Timetable | Weekly periods; overlapping teacher, room, or class bookings are blocked |
| Finance | Administrator-only invoices, manual payments, balances, and overdue summary |
| Exams | Create exams, enter marks, validate maximum marks, and view percentages |
| Report Cards | Export a PDF containing exam, attendance, and fee account summaries |
| Notices | Administrator-published in-app staff notices; users can mark notices read |
| Audit Log | Administrator view of operations actions |
| Database backup | Administrator-only SQLite backup and validated restore |

Payments are entered manually; there is no payment gateway or bank reconciliation. Notices are in-app only; there is no email/SMS delivery or parent/student portal.

## Student record import format

~~~csv
roll_no,name,course,marks
201,Example Student,Computer Science,88.5
~~~

Accepted header aliases include Roll No, Student Name, Subject, and Score. Roll numbers must be positive whole numbers, names and courses cannot be empty, and marks must be finite values from 0 to 100.

## Grading scale

| Marks | Grade |
|---:|:---:|
| 90–100 | A+ |
| 80–89 | A |
| 70–79 | B |
| 60–69 | C |
| 50–59 | D |
| Below 50 | F |

## Local data and backups

The app creates a data directory beside the desktop script. It contains users.csv, students.csv, activity_log.csv, school_operations.sqlite3, and the CSV import backup folder. These files may contain personal information and are excluded from Git by .gitignore; never commit them or upload them to a public issue.

The SQLite operations database is **not encrypted at rest**. File permissions are best-effort and operating-system dependent. Make private, verified backups and follow your school's retention rules.

## Upgrading an existing installation

Older local data folders may still contain the former starter administrator. Do not delete the folder to force first-run setup; it also contains student records and logs.

1. Close EduDash and make a verified private backup of the complete data directory.
2. Sign in with an account you control. Treat the former starter credential and any reused password as compromised.
3. Create a staff account with a unique password, then promote it to administrator from the Users page.
4. Sign out and verify that the new administrator can sign in.
5. Only after verification, remove the former starter account and rotate reused passwords.

If the previous administrator is inaccessible, keep the original backup and perform a controlled recovery on a separate copy.

## Security and production limitations

EduDash is a local learning/small-office project, not a production school information system.

- Passwords use PBKDF2-HMAC-SHA256 with per-user random salts.
- Login throttling is process-local and can be bypassed by restarting the application.
- CSV account/student data and the operations SQLite database are not encrypted at rest.
- The SQLite operations database is separate from the CSV account/student store; this is not yet a unified database migration.
- Finance visibility is restricted in the desktop UI, but this is not a server-side multi-tenant authorization architecture.
- There is no MFA, administrator-assisted account recovery, guardian portal, outbound email/SMS service, online payment gateway, or multi-campus isolation.
- The app has not had an independent security review, privacy impact assessment, or real-school acceptance test.
- Historical CSV records may remain in earlier public Git objects or in forks/clones; current-branch deletion does not scrub them.

**Do not deploy with real student records until the historic exposure is addressed, an independent security/privacy review is complete, the data is encrypted and access controls are reviewed, backups are tested, and the target school environment has been validated.**

## Development and tests

~~~bash
python -m unittest discover -s tests -v
python -m compileall -q "Student Managment System" edudash_core.py school_operations.py school_operations_ui.py
~~~

The tests use temporary directories and SQLite databases. PDF report-card generation uses ReportLab from requirements.txt.

## Contributing

1. Fork the repo.
2. Create a branch: git checkout -b feature/your-change.
3. Add or update tests.
4. Run the test commands.
5. Open a pull request.

## License

Released under the Apache License, Version 2.0.
