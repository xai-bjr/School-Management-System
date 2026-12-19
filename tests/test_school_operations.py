import os
import sqlite3
import tempfile
import unittest
from datetime import date
from types import SimpleNamespace

from school_operations import SchoolOperationsError, SchoolOperationsStore


class SchoolOperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = SchoolOperationsStore(os.path.join(self.temp.name, "operations.sqlite3"))
        self.store.sync_students([
            SimpleNamespace(roll_no=1, name="Ayesha Khan", course="Science"),
            SimpleNamespace(roll_no=2, name="Hamza Ali", course="Mathematics"),
        ], actor="test")

    def tearDown(self):
        self.temp.cleanup()

    def test_attendance_upsert_and_summary(self):
        day = date.today().isoformat()
        self.store.mark_attendance(1, day, "Present", "admin")
        self.store.mark_attendance(1, day, "Late", "admin", "Arrived after the bell")
        rows = self.store.list_attendance(day)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "Late")
        self.assertEqual(self.store.attendance_summary(1)["Late"], 1)

    def test_attendance_rejects_invalid_status_date_and_student(self):
        with self.assertRaises(SchoolOperationsError):
            self.store.mark_attendance(1, "2026/01/01", "Present", "admin")
        with self.assertRaises(SchoolOperationsError):
            self.store.mark_attendance(1, date.today().isoformat(), "Unknown", "admin")
        with self.assertRaises(SchoolOperationsError):
            self.store.mark_attendance(999, date.today().isoformat(), "Present", "admin")

    def test_timetable_blocks_teacher_room_and_class_conflicts(self):
        self.store.add_timetable_entry(0, "Math", "Grade 9", "Teacher A", "R1", "09:00", "10:00", "admin")
        attempts = [
            (0, "Science", "Grade 10", "Teacher B", "R1", "09:30", "10:30"),
            (0, "Science", "Grade 10", "Teacher A", "R2", "09:30", "10:30"),
            (0, "Science", "Grade 9", "Teacher C", "R2", "09:30", "10:30"),
        ]
        for args in attempts:
            with self.subTest(args=args), self.assertRaises(SchoolOperationsError):
                self.store.add_timetable_entry(*args, "admin")

    def test_adjacent_timetable_periods_are_allowed(self):
        self.store.add_timetable_entry(0, "Math", "Grade 9", "Teacher A", "R1", "09:00", "10:00", "admin")
        self.store.add_timetable_entry(0, "Science", "Grade 9", "Teacher A", "R1", "10:00", "11:00", "admin")
        self.assertEqual(len(self.store.list_timetable()), 2)

    def test_invalid_timetable_interval_is_rejected(self):
        with self.assertRaises(SchoolOperationsError):
            self.store.add_timetable_entry(0, "Math", "G9", "Teacher", "R1", "10:00", "09:00", "admin")

    def test_invoice_and_partial_payments_compute_balance(self):
        day = date.today().isoformat()
        invoice = self.store.create_invoice(1, "Term tuition", "1000.00", day, day, "admin")
        self.store.record_payment(invoice, "400", "cash", "admin")
        self.store.record_payment(invoice, "600", "bank transfer", "admin")
        row = self.store.list_invoices()[0]
        self.assertEqual(row["paid_cents"], 100000)
        self.assertEqual(row["balance_cents"], 0)
        self.assertEqual(row["status"], "Paid")

    def test_overpayment_is_rejected(self):
        day = date.today().isoformat()
        invoice = self.store.create_invoice(1, "Exam fee", 250, day, day, "admin")
        self.store.record_payment(invoice, 200, "cash", "admin")
        with self.assertRaises(SchoolOperationsError):
            self.store.record_payment(invoice, 51, "cash", "admin")

    def test_invoice_rejects_invalid_amount_and_due_date(self):
        with self.assertRaises(SchoolOperationsError):
            self.store.create_invoice(1, "Fee", "NaN", "2026-01-01", "2026-01-01", "admin")
        with self.assertRaises(SchoolOperationsError):
            self.store.create_invoice(1, "Fee", 100, "2026-05-02", "2026-05-01", "admin")

    def test_fee_summary_reports_outstanding(self):
        day = date.today().isoformat()
        invoice = self.store.create_invoice(1, "Term", 1000, day, day, "admin")
        self.store.record_payment(invoice, 250, "cash", "admin")
        self.assertEqual(self.store.fee_summary()["outstanding_cents"], 75000)

    def test_exam_results_are_bounded_by_maximum_marks(self):
        exam = self.store.create_exam("Midterm", "Science", date.today().isoformat(), 50, "admin")
        self.store.record_exam_result(exam, 1, 47.5, "teacher")
        with self.assertRaises(SchoolOperationsError):
            self.store.record_exam_result(exam, 2, 51, "teacher")
        self.assertEqual(self.store.list_exam_results()[0]["percentage"], 95.0)

    def test_duplicate_exam_is_rejected(self):
        day = date.today().isoformat()
        self.store.create_exam("Final", "Science", day, 100, "admin")
        with self.assertRaises(SchoolOperationsError):
            self.store.create_exam("Final", "Science", day, 100, "admin")

    def test_report_data_combines_attendance_exams_and_fees(self):
        day = date.today().isoformat()
        self.store.mark_attendance(1, day, "Present", "admin")
        exam = self.store.create_exam("Quiz", "Science", day, 20, "admin")
        self.store.record_exam_result(exam, 1, 18, "teacher")
        self.store.create_invoice(1, "Lab fee", 300, day, day, "admin")
        report = self.store.student_report(1)
        self.assertEqual(report["exams"][0]["percentage"], 90.0)
        self.assertEqual(report["attendance"]["Present"], 1)
        self.assertEqual(report["invoices"][0]["total_cents"], 30000)

    def test_notices_are_targeted_and_can_be_marked_read(self):
        note = self.store.create_notice("all", "School update", "Holiday tomorrow", "admin")
        self.store.create_notice("teacher1", "Class", "Submit grades", "admin")
        self.assertEqual(len(self.store.list_notices("teacher1")), 2)
        self.store.mark_notice_read(note, "teacher1")
        row = next(x for x in self.store.list_notices("teacher1") if x["id"] == note)
        self.assertTrue(row["read_at"])

    def test_audit_log_records_operations(self):
        self.store.mark_attendance(1, date.today().isoformat(), "Present", "admin")
        actions = {x["action"] for x in self.store.audit_events()}
        self.assertIn("SYNC_STUDENTS", actions)
        self.assertIn("MARK_ATTENDANCE", actions)

    def test_backup_and_restore(self):
        day = date.today().isoformat()
        self.store.mark_attendance(1, day, "Present", "admin")
        backup = os.path.join(self.temp.name, "backup.sqlite3")
        self.store.backup_to(backup)
        self.store.mark_attendance(2, day, "Absent", "admin")
        self.store.restore_from(backup)
        rows = self.store.list_attendance(day)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["roll_no"], 1)

    def test_pdf_report_card_is_written(self):
        day = date.today().isoformat()
        exam = self.store.create_exam("Final", "Science", day, 100, "admin")
        self.store.record_exam_result(exam, 1, 91, "teacher")
        self.store.mark_attendance(1, day, "Present", "admin")
        self.store.create_invoice(1, "Term fee", 500, day, day, "admin")
        target = os.path.join(self.temp.name, "report.pdf")
        self.store.export_report_card_pdf(1, target)
        with open(target, "rb") as pdf:
            self.assertEqual(pdf.read(4), b"%PDF")

    def test_removed_student_is_retired_but_history_is_preserved(self):
        day = date.today().isoformat()
        self.store.mark_attendance(1, day, "Present", "admin")
        self.store.sync_students([
            SimpleNamespace(roll_no=2, name="Hamza Ali", course="Mathematics")
        ], actor="admin")
        self.assertEqual([x["roll_no"] for x in self.store.students()], [2])
        self.assertEqual(len(self.store.list_attendance(day)), 1)
        with self.assertRaises(SchoolOperationsError):
            self.store.mark_attendance(1, day, "Absent", "admin")
        with self.assertRaises(SchoolOperationsError):
            self.store.create_invoice(1, "Old student fee", 100, day, day, "admin")

    def test_schema_v1_database_migrates_to_v2(self):
        legacy = os.path.join(self.temp.name, "legacy.sqlite3")
        with sqlite3.connect(legacy) as db:
            db.execute("CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
            db.execute("INSERT INTO schema_migrations VALUES(1, '2026-01-01T00:00:00Z')")
            db.execute("CREATE TABLE students(roll_no INTEGER PRIMARY KEY, name TEXT NOT NULL, course TEXT NOT NULL)")
            db.execute("INSERT INTO students VALUES(17, 'Legacy Student', 'Science')")
        migrated = SchoolOperationsStore(legacy)
        self.assertEqual(migrated.students()[0]["active"], 1)
        with sqlite3.connect(legacy) as db:
            self.assertEqual(db.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0], 2)

    def test_restore_rejects_unrecognised_database(self):
        invalid = os.path.join(self.temp.name, "invalid.sqlite3")
        with sqlite3.connect(invalid) as db:
            db.execute("CREATE TABLE notes(body TEXT)")
        with self.assertRaises(SchoolOperationsError):
            self.store.restore_from(invalid)


if __name__ == "__main__":
    unittest.main()
