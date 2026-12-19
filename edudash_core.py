"""EduDash storage, account security, and student-record logic."""
import csv
import hashlib
import hmac
import math
import os
import re
import secrets
import shutil
from datetime import datetime

# ======================================================================
#  PATHS & CONSTANTS
# ======================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
USERS_CSV = os.path.join(DATA_DIR, "users.csv")
STUDENTS_CSV = os.path.join(DATA_DIR, "students.csv")
LOG_CSV = os.path.join(DATA_DIR, "activity_log.csv")

USER_FIELDS = ["username", "full_name", "role", "salt", "password_hash", "created"]
STUDENT_FIELDS = ["roll_no", "name", "course", "marks"]
LOG_FIELDS = ["timestamp", "user", "action", "detail"]

PBKDF2_ROUNDS = 200_000
GRADES = ["A+", "A", "B", "C", "D", "F"]
PASS_MARK = 50

ACCENT = "#6366F1"
ACCENT_HOVER = "#4F46E5"
DANGER = "#EF4444"
DANGER_HOVER = "#DC2626"
SUCCESS = "#10B981"


# ======================================================================
#  LOW-LEVEL CSV HELPERS
# ======================================================================
def _restrict_permissions(path, directory=False):
    try:
        os.chmod(path, 0o700 if directory else 0o600)
    except OSError:
        pass



def configure_data_dir(directory):
    """Place data beside the GUI script; tests can supply an isolated folder."""
    global DATA_DIR, BACKUP_DIR, USERS_CSV, STUDENTS_CSV, LOG_CSV
    DATA_DIR = os.path.abspath(directory)
    BACKUP_DIR = os.path.join(DATA_DIR, "backups")
    USERS_CSV = os.path.join(DATA_DIR, "users.csv")
    STUDENTS_CSV = os.path.join(DATA_DIR, "students.csv")
    LOG_CSV = os.path.join(DATA_DIR, "activity_log.csv")

def ensure_dirs():
    os.makedirs(DATA_DIR, mode=0o700, exist_ok=True)
    os.makedirs(BACKUP_DIR, mode=0o700, exist_ok=True)
    _restrict_permissions(DATA_DIR, directory=True)
    _restrict_permissions(BACKUP_DIR, directory=True)

def read_rows(path):
    """Read a CSV into a list of dicts. Returns [] if file is missing."""
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_rows(path, fields, rows):
    """Atomically write CSV data using a unique owner-only temporary file."""
    ensure_dirs()
    tmp = f"{path}.{os.getpid()}.{secrets.token_hex(6)}.tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp, path)
        _restrict_permissions(path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass

def safe_cell(value):
    """Neutralise spreadsheet formulas even when preceded by whitespace."""
    text = str(value)
    probe = text.lstrip(" \t\r\n")
    return "'" + text if probe.startswith(("=", "+", "-", "@")) else text

def log_action(user, action, detail=""):
    ensure_dirs()
    new_file = not os.path.exists(LOG_CSV)
    fd = os.open(LOG_CSV, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new_file:
            writer.writerow(LOG_FIELDS)
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user, action, detail])
    _restrict_permissions(LOG_CSV)

# ======================================================================
#  USERS (login / sign up)
# ======================================================================
class UserStore:
    """CSV-backed accounts with first-run administrator setup and role safeguards."""

    def __init__(self):
        ensure_dirs()

    @staticmethod
    def _hash(password, salt_hex=None):
        salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
        return salt.hex(), digest.hex()

    @staticmethod
    def _validate_account(full_name, username, password, confirm):
        full_name, username = full_name.strip(), username.strip()
        if not full_name:
            return None, "Full name is required."
        if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
            return None, "Username: 3-20 letters, digits or underscore."
        if len(password) < 12 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
            return None, "Use a password of at least 12 characters containing a letter and a digit."
        if password != confirm:
            return None, "Passwords do not match."
        return (full_name, username), ""

    def all(self):
        return read_rows(USERS_CSV)

    def find(self, username):
        needle = str(username).strip().casefold()
        return next((u for u in self.all()
                     if str(u.get("username", "")).casefold() == needle), None)

    def needs_initial_setup(self):
        # Do not offer unauthenticated bootstrap over an existing account file.
        return not self.all()

    def create_initial_admin(self, full_name, username, password, confirm):
        account, error = self._validate_account(full_name, username, password, confirm)
        if error:
            return False, error
        lock_path = USERS_CSV + ".bootstrap.lock"
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return False, "Administrator setup is already running in another app window."
        try:
            if self.all():
                return False, "Accounts already exist. Initial administrator setup is disabled."
            full_name, username = account
            salt, password_hash = self._hash(password)
            write_rows(USERS_CSV, USER_FIELDS, [{
                "username": username, "full_name": full_name, "role": "admin",
                "salt": salt, "password_hash": password_hash,
                "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }])
            log_action(username, "INITIAL_ADMIN_CREATED", "First administrator configured")
            return True, "Administrator account created."
        finally:
            os.close(fd)
            try:
                os.remove(lock_path)
            except FileNotFoundError:
                pass

    def signup(self, full_name, username, password, confirm):
        if self.admin_count() == 0:
            return False, "An administrator must be configured before staff can register."
        account, error = self._validate_account(full_name, username, password, confirm)
        if error:
            return False, error
        full_name, username = account
        if self.find(username):
            return False, "That username is already taken."
        salt, password_hash = self._hash(password)
        rows = self.all()
        rows.append({
            "username": username, "full_name": full_name, "role": "staff",
            "salt": salt, "password_hash": password_hash,
            "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        write_rows(USERS_CSV, USER_FIELDS, rows)
        log_action(username, "SIGNUP", "New staff account created")
        return True, "Account created! You can log in now."

    def authenticate(self, username, password):
        user = self.find(username)
        if not user:
            self._hash(password)  # Reduce username-enumeration timing signals.
            return None
        try:
            _, calculated = self._hash(password, user["salt"])
            stored = user["password_hash"]
        except (KeyError, TypeError, ValueError):
            return None
        return user if hmac.compare_digest(calculated, stored) else None

    def change_password(self, username, current_password, new_password, confirm):
        """Change an account password only after verifying its current password."""
        user = self.authenticate(username, current_password)
        if user is None:
            return False, "Current password is incorrect."
        if new_password == current_password:
            return False, "Choose a password different from the current password."
        _, error = self._validate_account(user["full_name"], username, new_password, confirm)
        if error:
            return False, error
        salt, password_hash = self._hash(new_password)
        rows = self.all()
        for row in rows:
            if row.get("username", "").casefold() == username.casefold():
                row["salt"] = salt
                row["password_hash"] = password_hash
                break
        write_rows(USERS_CSV, USER_FIELDS, rows)
        log_action(username, "PASSWORD_CHANGED", "Password changed by account owner")
        return True, "Password changed successfully."

    def admin_count(self):
        return sum(1 for user in self.all() if user.get("role") == "admin")

    def set_role(self, username, role):
        if role not in {"admin", "staff"}:
            raise ValueError("Role must be admin or staff.")
        rows = self.all()
        target = next((u for u in rows
                       if u.get("username", "").casefold() == username.casefold()), None)
        if target is None:
            raise KeyError("User not found.")
        if target.get("role") == "admin" and role == "staff" and self.admin_count() <= 1:
            raise ValueError("Cannot demote the last administrator.")
        target["role"] = role
        write_rows(USERS_CSV, USER_FIELDS, rows)

    def delete(self, username):
        rows = self.all()
        target = next((u for u in rows
                       if u.get("username", "").casefold() == username.casefold()), None)
        if target is None:
            raise KeyError("User not found.")
        if target.get("role") == "admin" and self.admin_count() <= 1:
            raise ValueError("Cannot delete the last administrator.")
        write_rows(USERS_CSV, USER_FIELDS,
                   [u for u in rows if u.get("username", "").casefold() != username.casefold()])

# ======================================================================
#  STUDENTS
# ======================================================================
class Student:
    def __init__(self, roll_no, name, course, marks):
        self.roll_no = int(roll_no)
        self.name = name
        self.course = course
        self.marks = float(marks)

    @property
    def grade(self):
        for limit, g in ((90, "A+"), (80, "A"), (70, "B"), (60, "C"), (50, "D")):
            if self.marks >= limit:
                return g
        return "F"

    @property
    def status(self):
        return "Pass" if self.marks >= PASS_MARK else "Fail"

    def as_row(self):
        return {"roll_no": self.roll_no, "name": self.name,
                "course": self.course, "marks": self.marks}


def parse_student(row):
    """Validate one CSV row -> Student. Raises ValueError with a readable message."""
    try:
        roll = int(str(row.get("roll_no", "")).strip())
    except ValueError:
        raise ValueError("roll_no must be a whole number")
    if roll <= 0:
        raise ValueError("roll_no must be positive")
    name = str(row.get("name", "")).strip()
    course = str(row.get("course", "")).strip()
    if not name or not course:
        raise ValueError("name and course cannot be empty")
    try:
        marks = float(str(row.get("marks", "")).strip())
    except ValueError:
        raise ValueError("marks must be a number")
    if not math.isfinite(marks) or not 0 <= marks <= 100:
        raise ValueError("marks must be a finite number between 0 and 100")
    return Student(roll, name, course, marks)


HEADER_ALIASES = {
    "roll_no": "roll_no", "roll": "roll_no", "rollno": "roll_no", "roll_number": "roll_no", "id": "roll_no",
    "name": "name", "full_name": "name", "student_name": "name",
    "course": "course", "subject": "course", "program": "course",
    "marks": "marks", "score": "marks", "grade_points": "marks",
}


class StudentStore:
    def __init__(self):
        ensure_dirs()
        self.students = {}
        if os.path.exists(STUDENTS_CSV):
            self.load()
        else:
            # Start with a blank register. Never seed real school data with demo pupils.
            self.save()

    def load(self):
        self.students.clear()
        for row in read_rows(STUDENTS_CSV):
            try:
                s = parse_student(row)
                self.students[s.roll_no] = s
            except ValueError:
                continue  # skip corrupt rows instead of crashing

    def save(self):
        write_rows(STUDENTS_CSV, STUDENT_FIELDS,
                   [s.as_row() for s in sorted(self.students.values(), key=lambda s: s.roll_no)])

    def courses(self):
        return sorted({s.course for s in self.students.values()})

    def backup(self):
        if os.path.exists(STUDENTS_CSV):
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest = os.path.join(BACKUP_DIR, f"students_{stamp}.csv")
            shutil.copy2(STUDENTS_CSV, dest)
            return dest

    def import_file(self, path, overwrite):
        """Returns dict(added, updated, skipped, errors[list of str])."""
        result = {"added": 0, "updated": 0, "skipped": 0, "errors": []}
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                raise ValueError("The file is empty.")
            mapping = {}
            for h in reader.fieldnames:
                key = HEADER_ALIASES.get(h.strip().lower().replace(" ", "_"))
                if key:
                    mapping[h] = key
            missing = set(STUDENT_FIELDS) - set(mapping.values())
            if missing:
                raise ValueError("Missing column(s): " + ", ".join(sorted(missing))
                                 + "\nExpected: roll_no, name, course, marks")
            for line_no, raw in enumerate(reader, start=2):
                row = {mapping[k]: v for k, v in raw.items() if k in mapping}
                try:
                    s = parse_student(row)
                except ValueError as e:
                    result["errors"].append(f"Line {line_no}: {e}")
                    continue
                if s.roll_no in self.students:
                    if overwrite:
                        self.students[s.roll_no] = s
                        result["updated"] += 1
                    else:
                        result["skipped"] += 1
                else:
                    self.students[s.roll_no] = s
                    result["added"] += 1
        self.save()
        return result

    def export_file(self, path, students):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel opens it cleanly
            w = csv.writer(f)
            w.writerow(["roll_no", "name", "course", "marks", "grade", "status"])
            for s in students:
                w.writerow([s.roll_no, safe_cell(s.name), safe_cell(s.course),
                            s.marks, s.grade, s.status])

    @staticmethod
    def write_template(path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(STUDENT_FIELDS)
            w.writerow([201, "Example Student", "Computer Science", 88.5])


