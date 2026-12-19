# Security and privacy notes

## Public-history exposure

Earlier public commits in this repository included local CSV files under the application data directory. Those files may contain student details, account names, salts, password hashes, and activity records. A later deletion from the current branch does not erase those earlier Git objects or clones.

Treat all information in those historical files as exposed. Rotate any credentials that may have been reused elsewhere, review access to accounts that shared those credentials, and notify affected people where required by your organisation's policy and applicable law.

Before redistribution, scrub the historical files from every branch and tag, review forks and cached copies, and verify the result. Rewriting public Git history is disruptive and does not guarantee removal of copies already made by others. For a clean public release, a new repository containing only reviewed source may be safer.

## Application controls

- No shared built-in administrator credential is created.
- The first administrator is created by a setup screen and receives a password hash with a random salt.
- Bootstrap is permitted only when the account file is empty.
- Store-level rules prevent demoting or deleting the final administrator.
- Data directories and files receive restrictive POSIX permissions where supported; Windows users must secure the directory with Windows ACLs.
- CSV exports neutralise formula-like cells, and imports validate finite marks and positive roll numbers.
- Student records, accounts, and logs remain unencrypted CSV files on disk.
- GUI login throttling is process-local and can be bypassed by restarting the application.

## Deployment status

EduDash is a local learning/small-office application. It has not received an independent security review, privacy impact assessment, concurrency testing, or school data-protection assessment. Do not use it with real student records until those gaps and the Git history exposure have been addressed.
