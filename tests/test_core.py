import csv
import os
import tempfile
import unittest

import edudash_core as core


class DataLayerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        core.configure_data_dir(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_first_run_has_no_shared_default_account(self):
        users = core.UserStore()
        self.assertTrue(users.needs_initial_setup())
        self.assertEqual(users.all(), [])
        self.assertIsNone(users.authenticate("admin", "anything"))

    def test_first_account_is_admin_and_password_is_salted_hash(self):
        users = core.UserStore()
        ok, message = users.create_initial_admin(
            "School Owner", "school_admin", "StrongPassword2026", "StrongPassword2026"
        )
        self.assertTrue(ok, message)
        row = users.find("school_admin")
        self.assertEqual(row["role"], "admin")
        self.assertNotEqual(row["password_hash"], "StrongPassword2026")
        self.assertNotEqual(row["salt"], "")
        self.assertTrue(users.authenticate("school_admin", "StrongPassword2026"))
        self.assertIsNone(users.authenticate("school_admin", "wrong-password"))

    def test_bootstrap_cannot_run_again(self):
        users = core.UserStore()
        self.assertTrue(users.create_initial_admin(
            "School Owner", "school_admin", "StrongPassword2026", "StrongPassword2026"
        )[0])
        ok, message = users.create_initial_admin(
            "Another Owner", "another_admin", "DifferentPassword2026", "DifferentPassword2026"
        )
        self.assertFalse(ok)
        self.assertIn("already exist", message)
        self.assertEqual(users.admin_count(), 1)

    def test_invalid_password_and_username_are_rejected(self):
        users = core.UserStore()
        ok, message = users.create_initial_admin("Owner", "x", "short123", "short123")
        self.assertFalse(ok)
        self.assertTrue(message)

    def test_signup_requires_admin_and_creates_staff(self):
        users = core.UserStore()
        ok, message = users.signup("Staff Member", "staff_user", "StaffPassword2026",
                                   "StaffPassword2026")
        self.assertFalse(ok)
        self.assertIn("administrator", message.lower())
        users.create_initial_admin("Owner", "school_admin", "StrongPassword2026",
                                   "StrongPassword2026")
        ok, message = users.signup("Staff Member", "staff_user", "StaffPassword2026",
                                   "StaffPassword2026")
        self.assertTrue(ok, message)
        self.assertEqual(users.find("staff_user")["role"], "staff")

    def test_last_admin_cannot_be_demoted_or_deleted(self):
        users = core.UserStore()
        users.create_initial_admin("Owner", "school_admin", "StrongPassword2026",
                                   "StrongPassword2026")
        with self.assertRaises(ValueError):
            users.set_role("school_admin", "staff")
        with self.assertRaises(ValueError):
            users.delete("school_admin")

    def test_user_can_change_password_with_current_password(self):
        users = core.UserStore()
        users.create_initial_admin("Owner", "school_admin", "StrongPassword2026", "StrongPassword2026")
        ok, message = users.change_password("school_admin", "StrongPassword2026",
                                            "AnotherStrong2026", "AnotherStrong2026")
        self.assertTrue(ok, message)
        self.assertIsNone(users.authenticate("school_admin", "StrongPassword2026"))
        self.assertTrue(users.authenticate("school_admin", "AnotherStrong2026"))

    def test_password_change_rejects_wrong_current_password(self):
        users = core.UserStore()
        users.create_initial_admin("Owner", "school_admin", "StrongPassword2026", "StrongPassword2026")
        ok, _ = users.change_password("school_admin", "wrong-password",
                                      "AnotherStrong2026", "AnotherStrong2026")
        self.assertFalse(ok)

    def test_student_store_starts_empty(self):
        store = core.StudentStore()
        self.assertEqual(store.students, {})

    def test_student_validation_rejects_non_finite_marks(self):
        for value in ("nan", "inf", "-inf", "101", "-1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                core.parse_student({"roll_no": "1", "name": "A", "course": "Math",
                                    "marks": value})

    def test_grade_boundaries(self):
        expected = [(90, "A+"), (80, "A"), (70, "B"), (60, "C"), (50, "D"), (49.9, "F")]
        for marks, grade in expected:
            with self.subTest(marks=marks):
                self.assertEqual(core.Student(1, "Learner", "Math", marks).grade, grade)

    def test_csv_import_validates_rows_and_preserves_existing_records(self):
        store = core.StudentStore()
        store.students[1] = core.Student(1, "Original", "Math", 80)
        store.save()
        import_path = os.path.join(self.temp_dir.name, "import.csv")
        with open(import_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["roll_no", "name", "course", "marks"])
            writer.writerow([1, "Replacement", "Math", 91])
            writer.writerow([2, "New Student", "Science", 78])
            writer.writerow([3, "Bad Marks", "Science", "NaN"])
        result = store.import_file(import_path, overwrite=False)
        self.assertEqual(result["added"], 1)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(store.students[1].name, "Original")
        self.assertEqual(store.students[2].name, "New Student")

    def test_export_neutralises_formula_cells(self):
        store = core.StudentStore()
        student = core.Student(1, "  =HYPERLINK(\"x\")", "+SUM(1,2)", 99)
        output = os.path.join(self.temp_dir.name, "export.csv")
        store.export_file(output, [student])
        with open(output, newline="", encoding="utf-8-sig") as handle:
            row = list(csv.DictReader(handle))[0]
        self.assertTrue(row["name"].startswith("'"))
        self.assertTrue(row["course"].startswith("'"))


if __name__ == "__main__":
    unittest.main()
