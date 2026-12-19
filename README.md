# 🎓 EduDash — Student Management System

A Python desktop application for managing student records, marks, CSV imports/exports, and staff accounts. The GUI uses CustomTkinter; local records are stored as CSV files.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-Apache%202.0-blue)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

> **Security notice:** this repository's earlier public history included local CSV data and a fixed administrator bootstrap credential. The current branch removes the tracked data files and no longer creates a shared default account, but deleting files from the latest commit does **not** erase earlier Git history. Treat previously committed records and credentials as exposed. Rotate any reused credentials, notify affected people as appropriate, and scrub/recreate the public Git history before distributing this repository. Do not use this project with real student records until the history cleanup, a security review, privacy controls, and operational safeguards are complete.

## Features

- First-run administrator setup; there is no built-in username or password.
- Staff self-registration after an administrator has been configured.
- Role-based interface: administrators manage users and activity logs; staff manage, search, edit, and export records.
- Dashboard statistics, grade distribution, pass rate, top performer, and course averages.
- Student add/edit/delete, search, course filter, and sortable columns.
- CSV import with row validation, duplicate handling, and a pre-import backup.
- Filtered CSV export with spreadsheet formula-injection mitigation.
- Dark, light, and system appearance modes.
- Local CSV persistence with atomic writes and best-effort owner-only file permissions.
- Standard-library unit tests and GitHub Actions CI.

## Requirements

- Python 3.10 or newer.
- Tk support for the desktop GUI. On Debian/Ubuntu, install it with sudo apt install python3-tk.
- Dependencies from requirements.txt.

## Install and run

\`\`\`bash
git clone https://github.com/xai-bjr/School-Management-System.git
cd School-Management-System
python -m venv .venv

# Windows PowerShell
.\\.venv\\Scripts\\Activate.ps1

# macOS / Linux
# source .venv/bin/activate

python -m pip install -r requirements.txt
python "Student Managment System/StudentMangmentSystem002.py"
\`\`\`

On the first launch, create the administrator account in the setup screen. Use a unique password with at least 12 characters, including letters and digits. Staff accounts can be created from the Sign Up tab after the first administrator exists. No default login is supplied.

## Upgrading an existing installation

If you used an earlier version, your local data directory may still contain the old administrator account and existing school records. The new setup screen appears only when the users file is empty.

1. Close the application and make a private, verified backup of the complete local data directory.
2. Start the updated app and sign in to an account you control. Treat any old starter account or reused password as compromised.
3. Create a new staff account with a unique password of at least 12 characters.
4. From the administrator Users page, promote that account to admin.
5. Sign out, sign in to the new administrator account, and verify it works. Only then delete the old starter account.
6. Review every remaining account and rotate any credentials reused on other services.

Do not delete the local data directory merely to force the setup screen: that directory also contains student records and logs. If you cannot access the old administrator account, preserve the backup and perform a controlled recovery on a separate copy before changing the original data.


## Managing student records

- **Add:** create a student record with a unique positive roll number.
- **Edit:** select a row and choose Edit, or double-click the row.
- **Delete:** administrator only.
- **Search/filter/sort:** search by roll number, name, or course; filter by course; sort by column heading.
- **Import CSV:** administrator only. Duplicate roll numbers can be overwritten or skipped; invalid rows are reported.
- **Export CSV:** exports the currently visible filtered records.
- **Template:** creates a correctly formatted import template.

\`\`\`csv
roll_no,name,course,marks
201,Example Student,Computer Science,88.5
\`\`\`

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

On first launch, the application creates a data directory beside the Python application containing users.csv, students.csv, activity_log.csv, and a backups folder. These files can contain personal information. They are excluded from Git by .gitignore; never commit them or upload them to a public issue. Make encrypted, access-controlled backups under your school's retention rules.

## Security limitations

This is a local learning/small-office application, not a production school information system.

- Passwords use PBKDF2-HMAC-SHA256 with per-account random salts.
- The first administrator is created interactively; setup cannot bootstrap an administrator over an existing account file.
- The data layer prevents deletion or demotion of the last administrator.
- Login throttling is held in the current GUI process only and can be bypassed by restarting the app.
- CSV files are not encrypted at rest. File permissions are best-effort and depend on operating-system ACLs.
- There is no password-reset workflow, multi-factor authentication, central identity service, network access control, or tamper-resistant audit log.
- CSV storage is unsuitable for concurrent multi-user/networked deployments.
- Attendance, timetable, fees, portals, report cards, and integrations are not implemented.

**Do not use this app with real student records or deploy it on a school network without a proper database, access-control design, encryption, backup/recovery plan, privacy assessment, independent security review, and target-system testing.**

## Development and tests

\`\`\`bash
python -m unittest discover -s tests -v
python -m compileall -q "Student Managment System" edudash_core.py
\`\`\`

The test suite uses temporary directories and Python's standard library.

## Contributing

1. Fork the repository.
2. Create a branch: git checkout -b feature/your-change.
3. Add or update tests.
4. Run the test commands above.
5. Open a pull request.

## License

Released under the Apache License, Version 2.0.
