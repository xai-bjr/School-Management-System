"""Local SQLite school workflows for EduDash. The database is not encrypted at rest."""
from __future__ import annotations

import math
import os
import sqlite3
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


class SchoolOperationsError(ValueError):
    """A requested operation violates a school workflow rule."""


class SchoolOperationsStore:
    STATUSES = {"Present", "Absent", "Late", "Excused"}
    PAYMENT_METHODS = {"cash", "bank transfer", "card", "mobile wallet", "other"}

    def __init__(self, database_path):
        self.path = os.path.abspath(os.fspath(database_path))
        os.makedirs(os.path.dirname(self.path), mode=0o700, exist_ok=True)
        self._initialise()

    @staticmethod
    def _now():
        return datetime.utcnow().isoformat(timespec="seconds") + "Z"

    @staticmethod
    def _secure(path):
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=20000")
        self._secure(self.path)
        return db

    def _initialise(self):
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS students (
                    roll_no INTEGER PRIMARY KEY CHECK(roll_no > 0),
                    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
                    course TEXT NOT NULL CHECK(length(trim(course)) > 0),
                    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
                );
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY,
                    roll_no INTEGER NOT NULL REFERENCES students(roll_no) ON DELETE RESTRICT,
                    attendance_date TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('Present','Absent','Late','Excused')),
                    remarks TEXT NOT NULL DEFAULT '',
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(roll_no, attendance_date)
                );
                CREATE TABLE IF NOT EXISTS timetable (
                    id INTEGER PRIMARY KEY,
                    weekday INTEGER NOT NULL CHECK(weekday BETWEEN 0 AND 6),
                    course TEXT NOT NULL,
                    class_name TEXT NOT NULL,
                    teacher TEXT NOT NULL,
                    room TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_timetable_day
                    ON timetable(weekday,start_time,end_time);
                CREATE TABLE IF NOT EXISTS invoices (
                    id INTEGER PRIMARY KEY,
                    invoice_no TEXT NOT NULL UNIQUE,
                    roll_no INTEGER NOT NULL REFERENCES students(roll_no) ON DELETE RESTRICT,
                    description TEXT NOT NULL CHECK(length(trim(description)) > 0),
                    issue_date TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    total_cents INTEGER NOT NULL CHECK(total_cents > 0),
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY,
                    invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE RESTRICT,
                    payment_date TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
                    method TEXT NOT NULL CHECK(method IN ('cash','bank transfer','card','mobile wallet','other')),
                    reference TEXT NOT NULL DEFAULT '',
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS exams (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    course TEXT NOT NULL,
                    exam_date TEXT NOT NULL,
                    max_marks REAL NOT NULL CHECK(max_marks > 0),
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(name,course,exam_date)
                );
                CREATE TABLE IF NOT EXISTS exam_results (
                    id INTEGER PRIMARY KEY,
                    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
                    roll_no INTEGER NOT NULL REFERENCES students(roll_no) ON DELETE RESTRICT,
                    marks REAL NOT NULL CHECK(marks >= 0),
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(exam_id,roll_no)
                );
                CREATE TABLE IF NOT EXISTS notices (
                    id INTEGER PRIMARY KEY,
                    recipient TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    read_at TEXT
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    entity TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_log(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_notice_recipient ON notices(recipient,id DESC);
            """)
            version = db.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] or 0
            if version > 2:
                raise RuntimeError("The operations database schema is newer than this application.")
            if version == 0:
                db.execute("INSERT INTO schema_migrations(version,applied_at) VALUES(1,?)",
                           (self._now(),))
            columns = {row["name"] for row in db.execute("PRAGMA table_info(students)")}
            if "active" not in columns:
                db.execute("ALTER TABLE students ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))")
            if version < 2:
                db.execute("INSERT INTO schema_migrations(version,applied_at) VALUES(2,?)",
                           (self._now(),))
        self._secure(self.path)

    @staticmethod
    def _date(value):
        try:
            return date.fromisoformat(str(value).strip()).isoformat()
        except (TypeError, ValueError):
            raise SchoolOperationsError("Date must use YYYY-MM-DD format.")

    @staticmethod
    def _time(value):
        try:
            return datetime.strptime(str(value).strip(), "%H:%M").strftime("%H:%M")
        except (TypeError, ValueError):
            raise SchoolOperationsError("Time must use 24-hour HH:MM format.")

    @staticmethod
    def _cents(value):
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError):
            raise SchoolOperationsError("Enter a valid monetary amount.")
        if not amount.is_finite() or amount <= 0:
            raise SchoolOperationsError("Amount must be positive and finite.")
        cents = int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if cents < 1:
            raise SchoolOperationsError("Amount must be at least 0.01.")
        return cents

    def _audit(self, db, actor, action, entity, entity_id, detail=""):
        db.execute(
            """INSERT INTO audit_log(actor,action,entity,entity_id,detail,created_at)
               VALUES(?,?,?,?,?,?)""",
            (str(actor), action, entity, str(entity_id), detail, self._now())
        )

    def sync_students(self, students, actor="system"):
        rows = list(students)
        with self._connect() as db:
            # Retire removed register entries without deleting historical operations.
            db.execute("UPDATE students SET active=0")
            for student in rows:
                db.execute(
                    """INSERT INTO students(roll_no,name,course,active) VALUES(?,?,?,1)
                       ON CONFLICT(roll_no) DO UPDATE SET
                         name=excluded.name,course=excluded.course,active=1""",
                    (int(student.roll_no), str(student.name).strip(), str(student.course).strip())
                )
            self._audit(db, actor, "SYNC_STUDENTS", "students", len(rows),
                        f"Synced {len(rows)} active student records")

    def students(self):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM students WHERE active=1 ORDER BY roll_no")]

    def mark_attendance(self, roll_no, attendance_date, status, actor, remarks=""):
        day = self._date(attendance_date)
        if status not in self.STATUSES:
            raise SchoolOperationsError("Choose a valid attendance status.")
        with self._connect() as db:
            if not db.execute("SELECT 1 FROM students WHERE roll_no=? AND active=1 AND active=1", (int(roll_no),)).fetchone():
                raise SchoolOperationsError("Student does not exist in the current register.")
            db.execute(
                """INSERT INTO attendance(roll_no,attendance_date,status,remarks,actor,created_at)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(roll_no,attendance_date) DO UPDATE SET
                     status=excluded.status,remarks=excluded.remarks,
                     actor=excluded.actor,created_at=excluded.created_at""",
                (int(roll_no), day, status, str(remarks).strip(), actor, self._now())
            )
            self._audit(db, actor, "MARK_ATTENDANCE", "attendance", roll_no, f"{day}: {status}")

    def list_attendance(self, attendance_date=None):
        query = """SELECT a.id,a.roll_no,s.name,s.course,a.attendance_date,a.status,a.remarks,a.actor
                   FROM attendance a JOIN students s USING(roll_no)"""
        params = ()
        if attendance_date:
            query += " WHERE a.attendance_date=?"
            params = (self._date(attendance_date),)
        query += " ORDER BY a.attendance_date DESC,s.name COLLATE NOCASE"
        with self._connect() as db:
            return [dict(row) for row in db.execute(query, params)]

    def attendance_summary(self, roll_no, start_date=None, end_date=None):
        clauses, params = ["roll_no=?"], [int(roll_no)]
        if start_date:
            clauses.append("attendance_date>=?")
            params.append(self._date(start_date))
        if end_date:
            clauses.append("attendance_date<=?")
            params.append(self._date(end_date))
        with self._connect() as db:
            rows = db.execute(
                "SELECT status,COUNT(*) AS count FROM attendance WHERE "
                + " AND ".join(clauses) + " GROUP BY status", params
            )
            return {row["status"]: row["count"] for row in rows}

    def add_timetable_entry(self, weekday, course, class_name, teacher, room,
                            start_time, end_time, actor):
        try:
            day = int(weekday)
        except (TypeError, ValueError):
            raise SchoolOperationsError("Choose a valid weekday.")
        if not 0 <= day <= 6:
            raise SchoolOperationsError("Weekday must be between 0 and 6.")
        course, class_name, teacher, room = [
            str(item).strip() for item in (course, class_name, teacher, room)
        ]
        if not all((course, class_name, teacher, room)):
            raise SchoolOperationsError("Course, class, teacher, and room are required.")
        start, end = self._time(start_time), self._time(end_time)
        if start >= end:
            raise SchoolOperationsError("End time must be later than start time.")
        with self._connect() as db:
            clash = db.execute(
                """SELECT * FROM timetable
                   WHERE weekday=? AND start_time<? AND end_time>?
                     AND (room=? OR lower(teacher)=lower(?) OR lower(class_name)=lower(?))
                   LIMIT 1""",
                (day, end, start, room, teacher, class_name)
            ).fetchone()
            if clash:
                raise SchoolOperationsError("Timetable conflict: teacher, room, or class is already booked.")
            cursor = db.execute(
                """INSERT INTO timetable(weekday,course,class_name,teacher,room,start_time,end_time,actor,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (day, course, class_name, teacher, room, start, end, actor, self._now())
            )
            self._audit(db, actor, "ADD_PERIOD", "timetable", cursor.lastrowid, f"{start}-{end} {course}")
            return cursor.lastrowid

    def list_timetable(self):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM timetable ORDER BY weekday,start_time")]

    def delete_timetable_entry(self, entry_id, actor):
        with self._connect() as db:
            cursor = db.execute("DELETE FROM timetable WHERE id=?", (int(entry_id),))
            if not cursor.rowcount:
                raise SchoolOperationsError("Timetable entry not found.")
            self._audit(db, actor, "DELETE_PERIOD", "timetable", entry_id)

    def create_invoice(self, roll_no, description, amount, issue_date, due_date, actor):
        description = str(description).strip()
        issue, due = self._date(issue_date), self._date(due_date)
        if not description:
            raise SchoolOperationsError("Invoice description is required.")
        if due < issue:
            raise SchoolOperationsError("Due date cannot precede issue date.")
        cents = self._cents(amount)
        with self._connect() as db:
            if not db.execute("SELECT 1 FROM students WHERE roll_no=? AND active=1", (int(roll_no),)).fetchone():
                raise SchoolOperationsError("Student does not exist in the current register.")
            cursor = db.execute(
                """INSERT INTO invoices(invoice_no,roll_no,description,issue_date,due_date,total_cents,actor,created_at)
                   VALUES('PENDING',?,?,?,?,?,?,?)""",
                (int(roll_no), description, issue, due, cents, actor, self._now())
            )
            invoice_id = cursor.lastrowid
            invoice_no = f"EDU-{date.today().year}-{invoice_id:06d}"
            db.execute("UPDATE invoices SET invoice_no=? WHERE id=?", (invoice_no, invoice_id))
            self._audit(db, actor, "CREATE_INVOICE", "invoice", invoice_id, invoice_no)
            return invoice_id

    def list_invoices(self):
        with self._connect() as db:
            rows = db.execute(
                """SELECT i.id,i.invoice_no,i.roll_no,s.name,i.description,i.issue_date,i.due_date,
                          i.total_cents,COALESCE(SUM(p.amount_cents),0) AS paid_cents
                   FROM invoices i JOIN students s USING(roll_no)
                   LEFT JOIN payments p ON p.invoice_id=i.id
                   GROUP BY i.id ORDER BY i.id DESC"""
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["balance_cents"] = item["total_cents"] - item["paid_cents"]
            item["status"] = "Paid" if item["balance_cents"] == 0 else (
                "Partial" if item["paid_cents"] else "Unpaid")
            result.append(item)
        return result

    def fee_summary(self):
        items = self.list_invoices()
        return {
            "invoice_count": len(items),
            "total_cents": sum(x["total_cents"] for x in items),
            "paid_cents": sum(x["paid_cents"] for x in items),
            "outstanding_cents": sum(x["balance_cents"] for x in items),
            "overdue_count": sum(1 for x in items if x["balance_cents"]
                                 and x["due_date"] < date.today().isoformat())
        }

    def record_payment(self, invoice_id, amount, method, actor, payment_date=None, reference=""):
        cents = self._cents(amount)
        if method not in self.PAYMENT_METHODS:
            raise SchoolOperationsError("Choose a valid payment method.")
        day = self._date(payment_date or date.today().isoformat())
        with self._connect() as db:
            invoice = db.execute(
                """SELECT i.total_cents,COALESCE(SUM(p.amount_cents),0) AS paid
                   FROM invoices i LEFT JOIN payments p ON p.invoice_id=i.id
                   WHERE i.id=? GROUP BY i.id""", (int(invoice_id),)
            ).fetchone()
            if invoice is None:
                raise SchoolOperationsError("Invoice not found.")
            if cents > invoice["total_cents"] - invoice["paid"]:
                raise SchoolOperationsError("Payment exceeds outstanding balance.")
            cursor = db.execute(
                """INSERT INTO payments(invoice_id,payment_date,amount_cents,method,reference,actor,created_at)
                   VALUES(?,?,?,?,?,?,?)""",
                (int(invoice_id), day, cents, method, str(reference).strip(), actor, self._now())
            )
            self._audit(db, actor, "RECORD_PAYMENT", "payment", cursor.lastrowid, f"Invoice {invoice_id}")
            return cursor.lastrowid

    def create_exam(self, name, course, exam_date, max_marks, actor):
        name, course, day = str(name).strip(), str(course).strip(), self._date(exam_date)
        try:
            maximum = float(max_marks)
        except (ValueError, TypeError):
            raise SchoolOperationsError("Maximum marks must be numeric.")
        if not name or not course or not math.isfinite(maximum) or maximum <= 0:
            raise SchoolOperationsError("Valid exam name, course, and maximum marks are required.")
        with self._connect() as db:
            try:
                cursor = db.execute(
                    "INSERT INTO exams(name,course,exam_date,max_marks,actor,created_at) VALUES(?,?,?,?,?,?)",
                    (name, course, day, maximum, actor, self._now())
                )
            except sqlite3.IntegrityError as exc:
                raise SchoolOperationsError("Exam already exists for this course and date.") from exc
            self._audit(db, actor, "CREATE_EXAM", "exam", cursor.lastrowid, name)
            return cursor.lastrowid

    def list_exams(self):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM exams ORDER BY exam_date DESC,name")]

    def record_exam_result(self, exam_id, roll_no, marks, actor):
        try:
            score = float(marks)
        except (ValueError, TypeError):
            raise SchoolOperationsError("Marks must be numeric.")
        if not math.isfinite(score) or score < 0:
            raise SchoolOperationsError("Marks must be non-negative and finite.")
        with self._connect() as db:
            exam = db.execute("SELECT max_marks FROM exams WHERE id=?", (int(exam_id),)).fetchone()
            if exam is None:
                raise SchoolOperationsError("Exam not found.")
            if score > exam["max_marks"]:
                raise SchoolOperationsError("Marks exceed exam maximum.")
            if not db.execute("SELECT 1 FROM students WHERE roll_no=? AND active=1", (int(roll_no),)).fetchone():
                raise SchoolOperationsError("Student not found.")
            db.execute(
                """INSERT INTO exam_results(exam_id,roll_no,marks,actor,created_at) VALUES(?,?,?,?,?)
                   ON CONFLICT(exam_id,roll_no) DO UPDATE SET
                   marks=excluded.marks,actor=excluded.actor,created_at=excluded.created_at""",
                (int(exam_id), int(roll_no), score, actor, self._now())
            )
            self._audit(db, actor, "RECORD_RESULT", "result", f"{exam_id}:{roll_no}", f"{score:g}/{exam['max_marks']:g}")

    def list_exam_results(self):
        with self._connect() as db:
            return [dict(row) for row in db.execute(
                """SELECT r.id,r.exam_id,e.name AS exam_name,e.course,e.exam_date,r.roll_no,s.name AS student_name,
                          r.marks,e.max_marks,ROUND(r.marks*100/e.max_marks,1) AS percentage
                   FROM exam_results r JOIN exams e ON e.id=r.exam_id
                   JOIN students s USING(roll_no) ORDER BY e.exam_date DESC,s.name"""
            )]

    def student_report(self, roll_no):
        with self._connect() as db:
            student = db.execute("SELECT * FROM students WHERE roll_no=?", (int(roll_no),)).fetchone()
            if student is None:
                raise SchoolOperationsError("Student not found.")
            exams = db.execute(
                """SELECT e.name,e.exam_date,e.max_marks,r.marks,ROUND(r.marks*100/e.max_marks,1) AS percentage
                   FROM exam_results r JOIN exams e ON e.id=r.exam_id WHERE r.roll_no=? ORDER BY e.exam_date""",
                (int(roll_no),)
            ).fetchall()
            attendance = db.execute(
                "SELECT status,COUNT(*) AS count FROM attendance WHERE roll_no=? GROUP BY status",
                (int(roll_no),)
            ).fetchall()
            invoices = db.execute(
                """SELECT i.invoice_no,i.description,i.total_cents,COALESCE(SUM(p.amount_cents),0) AS paid_cents
                   FROM invoices i LEFT JOIN payments p ON p.invoice_id=i.id
                   WHERE i.roll_no=? GROUP BY i.id""", (int(roll_no),)
            ).fetchall()
        return {
            "student": dict(student), "exams": [dict(x) for x in exams],
            "attendance": {x["status"]:x["count"] for x in attendance},
            "invoices": [dict(x) for x in invoices]
        }

    def export_report_card_pdf(self, roll_no, destination):
        try:
            from xml.sax.saxutils import escape
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import Paragraph,SimpleDocTemplate,Spacer,Table,TableStyle
        except ImportError as exc:
            raise SchoolOperationsError("Install ReportLab from requirements.txt for PDF export.") from exc
        report, styles = self.student_report(roll_no), getSampleStyleSheet()
        def table(rows, widths):
            obj = Table(rows, repeatRows=1, colWidths=widths)
            obj.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#273B68")),
                ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                ("GRID",(0,0),(-1,-1),.4,colors.lightgrey),
                ("PADDING",(0,0),(-1,-1),6)
            ]))
            return obj
        student=report["student"]
        exams=[["Exam","Date","Marks","Max","%"]]+[
            [escape(x["name"]),x["exam_date"],str(x["marks"]),str(x["max_marks"]),str(x["percentage"])]
            for x in report["exams"]]
        if len(exams)==1: exams.append(["No results","","","",""])
        attendance=[["Attendance","Sessions"]]+[[k,str(v)] for k,v in report["attendance"].items()]
        if len(attendance)==1: attendance.append(["No records",""])
        fees=[["Invoice","Description","Total","Paid","Balance"]]
        for item in report["invoices"]:
            fees.append([item["invoice_no"],escape(item["description"]),f"{item['total_cents']/100:.2f}",
                f"{item['paid_cents']/100:.2f}",f"{(item['total_cents']-item['paid_cents'])/100:.2f}"])
        if len(fees)==1: fees.append(["No invoices","","","",""])
        story=[
            Paragraph("EduDash — Student Report Card",styles["Title"]),
            Paragraph(f"<b>Student:</b> {escape(student['name'])} &nbsp; <b>Roll:</b> {student['roll_no']}",styles["Normal"]),
            Paragraph(f"<b>Course:</b> {escape(student['course'])}",styles["Normal"]),Spacer(1,14),
            Paragraph("Examination Results",styles["Heading2"]),table(exams,[155,72,58,58,75]),Spacer(1,14),
            Paragraph("Attendance",styles["Heading2"]),table(attendance,[210,150]),Spacer(1,14),
            Paragraph("Fee Account",styles["Heading2"]),table(fees,[94,155,55,55,55])
        ]
        SimpleDocTemplate(str(destination),pagesize=A4).build(story)
        return str(destination)

    def create_notice(self, recipient, subject, body, actor):
        recipient,subject,body=(str(x).strip() for x in (recipient,subject,body))
        if not all((recipient,subject,body)):
            raise SchoolOperationsError("Recipient, subject, and message are required.")
        if len(subject)>140 or len(body)>4000:
            raise SchoolOperationsError("Notice is too long.")
        with self._connect() as db:
            cursor=db.execute("INSERT INTO notices(recipient,subject,body,actor,created_at) VALUES(?,?,?,?,?)",
                              (recipient,subject,body,actor,self._now()))
            self._audit(db,actor,"CREATE_NOTICE","notice",cursor.lastrowid,subject)
            return cursor.lastrowid

    def list_notices(self, username):
        with self._connect() as db:
            return [dict(x) for x in db.execute(
                "SELECT * FROM notices WHERE recipient IN ('all',?) ORDER BY id DESC",(str(username),))]

    def mark_notice_read(self, notice_id, username):
        with self._connect() as db:
            cursor=db.execute("UPDATE notices SET read_at=? WHERE id=? AND recipient IN ('all',?) AND read_at IS NULL",
                              (self._now(),int(notice_id),str(username)))
            if not cursor.rowcount:
                raise SchoolOperationsError("Notice not found or already read.")

    def audit_events(self, limit=100):
        with self._connect() as db:
            return [dict(x) for x in db.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
                                                 (max(1,min(int(limit),1000)),))]

    def backup_to(self, destination):
        target=os.path.abspath(os.fspath(destination))
        if target==self.path:
            raise SchoolOperationsError("Backup must be separate from the live database.")
        os.makedirs(os.path.dirname(target),exist_ok=True)
        if os.path.exists(target):
            raise SchoolOperationsError("Backup destination already exists.")
        with self._connect() as source, sqlite3.connect(target) as dest:
            source.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise SchoolOperationsError("Backup integrity check failed.")
        self._secure(target)
        return target

    def restore_from(self, backup_path):
        source=os.path.abspath(os.fspath(backup_path))
        if source==self.path or not os.path.isfile(source):
            raise SchoolOperationsError("Choose an existing backup file.")
        temporary=self.path+".restore.tmp"
        try:
            with sqlite3.connect(source) as src:
                if src.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                    raise SchoolOperationsError("Backup integrity check failed.")
                tables={x[0] for x in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                required={"schema_migrations","students","attendance","timetable","invoices",
                          "payments","exams","exam_results","notices","audit_log"}
                if not required.issubset(tables):
                    raise SchoolOperationsError("Unrecognised EduDash backup.")
                if src.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]!=1:
                    raise SchoolOperationsError("Unsupported backup schema.")
                with sqlite3.connect(temporary) as dest:
                    src.backup(dest)
                    if dest.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                        raise SchoolOperationsError("Restored copy failed integrity check.")
            with self._connect() as live:
                live.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            for suffix in ("-wal","-shm"):
                side=self.path+suffix
                if os.path.exists(side): os.remove(side)
            os.replace(temporary,self.path)
            self._secure(self.path)
        finally:
            if os.path.exists(temporary): os.remove(temporary)
        return True
