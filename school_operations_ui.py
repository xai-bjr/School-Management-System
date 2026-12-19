"""CustomTkinter UI for attendance, timetable, finance, exams, reports, and notices."""
import sqlite3
from datetime import date
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from school_operations import SchoolOperationsError

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class SchoolOperationsWindow(ctk.CTkToplevel):
    def __init__(self, parent, store, student_store, user):
        super().__init__(parent)
        self.title("EduDash — School Operations")
        self.geometry("1120x760")
        self.minsize(960, 640)
        self.store = store
        self.student_store = student_store
        self.user = user
        self.username = user["username"]
        self.is_admin = user["role"] == "admin"
        self.student_labels = {}
        self.exam_labels = {}
        self._sync_students()

        ctk.CTkLabel(self, text="School Operations",
                     font=ctk.CTkFont(size=25, weight="bold")).pack(anchor="w", padx=22, pady=(18, 2))
        ctk.CTkLabel(self, text="Attendance · timetable · finance · exams · reports · notices",
                     text_color=("gray40", "gray65")).pack(anchor="w", padx=22, pady=(0, 8))
        if self.is_admin:
            data_bar = ctk.CTkFrame(self, fg_color="transparent")
            data_bar.pack(fill="x", padx=18, pady=(0, 8))
            ctk.CTkButton(data_bar, text="Back up operations database",
                          command=self._backup_database, width=210).pack(side="left", padx=4)
            ctk.CTkButton(data_bar, text="Restore database",
                          command=self._restore_database, width=150,
                          fg_color="#B45353").pack(side="left", padx=4)

        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        tab_names = ["Attendance", "Timetable", "Finance", "Exams", "Report Cards", "Notices"]
        if self.is_admin:
            tab_names.append("Audit Log")
        for name in tab_names:
            self.tabs.add(name)

        self._build_attendance(self.tabs.tab("Attendance"))
        self._build_timetable(self.tabs.tab("Timetable"))
        self._build_finance(self.tabs.tab("Finance"))
        self._build_exams(self.tabs.tab("Exams"))
        self._build_reports(self.tabs.tab("Report Cards"))
        self._build_notices(self.tabs.tab("Notices"))
        if self.is_admin:
            self._build_audit(self.tabs.tab("Audit Log"))
        self.refresh_all()

    def _backup_database(self):
        path = filedialog.asksaveasfilename(
            parent=self, title="Back up operations database",
            defaultextension=".sqlite3", initialfile="edudash_operations_backup.sqlite3",
            filetypes=[("SQLite database", "*.sqlite3")])
        if path:
            self._run(lambda: self.store.backup_to(path), "Operations database backup created.")

    def _restore_database(self):
        if not self.is_admin:
            messagebox.showerror("Administrator required", "Only an administrator can restore the database.", parent=self)
            return
        path = filedialog.askopenfilename(
            parent=self, title="Select operations database backup",
            filetypes=[("SQLite database", "*.sqlite3"), ("All files", "*.*")])
        if not path:
            return
        confirmed = messagebox.askyesno(
            "Confirm database restore",
            "Restoring replaces the current operations database. Make a separate backup first. Continue?",
            parent=self)
        if confirmed:
            self._run(lambda: self.store.restore_from(path), "Operations database restored.")

    def _sync_students(self):
        self.store.sync_students(self.student_store.students.values(), actor=self.username)
        rows = self.store.students()
        self.student_labels = {f"{r['roll_no']} — {r['name']}": r["roll_no"] for r in rows}
        if not self.student_labels:
            self.student_labels = {"No students available": None}

    @staticmethod
    def _entry(parent, placeholder, default=""):
        widget = ctk.CTkEntry(parent, placeholder_text=placeholder, width=150, height=36)
        if default:
            widget.insert(0, default)
        return widget

    def _student_option(self, parent, width=220):
        values = list(self.student_labels)
        widget = ctk.CTkOptionMenu(parent, values=values, width=width)
        widget.set(values[0])
        return widget

    def _student_roll(self, widget):
        roll = self.student_labels.get(widget.get())
        if roll is None:
            raise SchoolOperationsError("Add student records on the Students page first.")
        return roll

    def _table(self, parent, columns, widths, height=10):
        panel = ctk.CTkFrame(parent, corner_radius=12)
        panel.pack(fill="both", expand=True, padx=8, pady=8)
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(0, weight=1)
        tree = ttk.Treeview(panel, columns=columns, show="headings", height=height, style="Edu.Treeview")
        for column, width in zip(columns, widths):
            tree.heading(column, text=column.replace("_", " ").title())
            tree.column(column, width=width, anchor="w")
        scrollbar = ctk.CTkScrollbar(panel, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=8)
        return tree

    @staticmethod
    def _fill(tree, rows, formatter):
        tree.delete(*tree.get_children())
        for row in rows:
            iid = row.get("id")
            tree.insert("", "end", iid=str(iid) if iid is not None else None,
                        values=[formatter(row, key) for key in tree["columns"]])

    def _run(self, callback, success_message=None):
        try:
            result = callback()
        except (SchoolOperationsError, sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror("Operation not completed", str(error), parent=self)
            return None
        if success_message:
            messagebox.showinfo("EduDash", success_message, parent=self)
        self.refresh_all()
        return result

    def _build_attendance(self, tab):
        form = ctk.CTkFrame(tab, fg_color="transparent")
        form.pack(fill="x", padx=8, pady=8)
        self.att_student = self._student_option(form)
        self.att_date = self._entry(form, "Date YYYY-MM-DD", date.today().isoformat())
        self.att_status = ctk.CTkOptionMenu(form, values=["Present", "Absent", "Late", "Excused"], width=135)
        self.att_status.set("Present")
        self.att_remarks = self._entry(form, "Remarks")
        for widget in (self.att_student, self.att_date, self.att_status, self.att_remarks):
            widget.pack(side="left", padx=4)
        ctk.CTkButton(form, text="Save attendance", command=self._save_attendance).pack(side="left", padx=4)
        ctk.CTkLabel(tab, text="One entry per student per date. Saving again updates that day's status.",
                     text_color=("gray40", "gray65")).pack(anchor="w", padx=12)
        self.att_tree = self._table(tab,
            ("attendance_date", "roll_no", "name", "course", "status", "remarks", "actor"),
            (105, 65, 145, 125, 85, 190, 100))

    def _save_attendance(self):
        self._run(lambda: self.store.mark_attendance(
            self._student_roll(self.att_student), self.att_date.get(), self.att_status.get(),
            self.username, self.att_remarks.get()), "Attendance saved.")

    def _build_timetable(self, tab):
        form = ctk.CTkFrame(tab, fg_color="transparent")
        form.pack(fill="x", padx=8, pady=8)
        self.tt_day = ctk.CTkOptionMenu(form, values=WEEKDAYS, width=120)
        self.tt_day.set("Monday")
        self.tt_course = self._entry(form, "Course")
        self.tt_class = self._entry(form, "Class / section")
        self.tt_teacher = self._entry(form, "Teacher")
        self.tt_room = self._entry(form, "Room")
        self.tt_start = self._entry(form, "Start HH:MM", "08:00")
        self.tt_end = self._entry(form, "End HH:MM", "08:45")
        for widget in (self.tt_day, self.tt_course, self.tt_class, self.tt_teacher,
                       self.tt_room, self.tt_start, self.tt_end):
            widget.pack(side="left", padx=3)
        ctk.CTkButton(form, text="Add period", command=self._add_period).pack(side="left", padx=3)
        ctk.CTkLabel(tab, text="Overlapping sessions are blocked for the same teacher, room, or class.",
                     text_color=("gray40", "gray65")).pack(anchor="w", padx=12)
        self.tt_tree = self._table(tab,
            ("weekday", "start_time", "end_time", "course", "class_name", "teacher", "room"),
            (80, 85, 85, 130, 120, 145, 90))
        actions = ctk.CTkFrame(tab, fg_color="transparent")
        actions.pack(fill="x", padx=8, pady=(0, 8))
        ctk.CTkButton(actions, text="Delete selected period", fg_color="#B45353",
                      command=self._delete_period).pack(side="left")

    def _add_period(self):
        self._run(lambda: self.store.add_timetable_entry(
            WEEKDAYS.index(self.tt_day.get()), self.tt_course.get(), self.tt_class.get(),
            self.tt_teacher.get(), self.tt_room.get(), self.tt_start.get(), self.tt_end.get(),
            self.username), "Timetable period added.")

    def _delete_period(self):
        selected = self.tt_tree.selection()
        if not selected:
            messagebox.showwarning("Select a period", "Select a timetable row first.", parent=self)
            return
        self._run(lambda: self.store.delete_timetable_entry(int(selected[0]), self.username),
                  "Period deleted.")

    def _build_finance(self, tab):
        if not self.is_admin:
            ctk.CTkLabel(tab, text="Finance records are available to administrators only.",
                         font=ctk.CTkFont(size=16, weight="bold")).pack(pady=30)
            return
        form = ctk.CTkFrame(tab, fg_color="transparent")
        form.pack(fill="x", padx=8, pady=8)
        self.fin_student = self._student_option(form)
        self.fin_desc = self._entry(form, "Invoice description")
        self.fin_amount = self._entry(form, "Amount")
        today = date.today().isoformat()
        self.fin_issue = self._entry(form, "Issue date", today)
        self.fin_due = self._entry(form, "Due date", today)
        for widget in (self.fin_student, self.fin_desc, self.fin_amount, self.fin_issue, self.fin_due):
            widget.pack(side="left", padx=3)
        ctk.CTkButton(form, text="Create invoice", command=self._create_invoice).pack(side="left", padx=3)
        self.fin_tree = self._table(tab,
            ("invoice_no", "roll_no", "name", "description", "total_cents", "paid_cents",
             "balance_cents", "status", "due_date"),
            (125, 55, 115, 130, 85, 85, 85, 75, 90))
        payment = ctk.CTkFrame(tab, fg_color="transparent")
        payment.pack(fill="x", padx=8, pady=(0, 8))
        self.pay_amount = self._entry(payment, "Payment amount")
        self.pay_method = ctk.CTkOptionMenu(payment,
            values=["cash", "bank transfer", "card", "mobile wallet", "other"], width=145)
        self.pay_method.set("cash")
        self.pay_ref = self._entry(payment, "Receipt / transaction reference")
        for widget in (self.pay_amount, self.pay_method, self.pay_ref):
            widget.pack(side="left", padx=4)
        ctk.CTkButton(payment, text="Record payment for selected invoice",
                      command=self._record_payment).pack(side="left", padx=4)
        self.fin_summary = ctk.CTkLabel(tab, text="", text_color=("gray40", "gray65"))
        self.fin_summary.pack(anchor="w", padx=12, pady=(0, 8))

    def _create_invoice(self):
        self._run(lambda: self.store.create_invoice(
            self._student_roll(self.fin_student), self.fin_desc.get(), self.fin_amount.get(),
            self.fin_issue.get(), self.fin_due.get(), self.username), "Invoice created.")

    def _record_payment(self):
        selected = self.fin_tree.selection()
        if not selected:
            messagebox.showwarning("Select an invoice", "Select an invoice row first.", parent=self)
            return
        self._run(lambda: self.store.record_payment(
            int(selected[0]), self.pay_amount.get(), self.pay_method.get(),
            self.username, reference=self.pay_ref.get()), "Payment recorded.")

    def _build_exams(self, tab):
        form = ctk.CTkFrame(tab, fg_color="transparent")
        form.pack(fill="x", padx=8, pady=8)
        self.exam_name = self._entry(form, "Exam name")
        self.exam_course = self._entry(form, "Course")
        self.exam_date = self._entry(form, "Exam date", date.today().isoformat())
        self.exam_max = self._entry(form, "Maximum marks", "100")
        for widget in (self.exam_name, self.exam_course, self.exam_date, self.exam_max):
            widget.pack(side="left", padx=4)
        ctk.CTkButton(form, text="Create exam", command=self._create_exam).pack(side="left", padx=4)
        self.exam_tree = self._table(tab, ("name", "course", "exam_date", "max_marks"),
                                     (190, 150, 120, 110), 6)
        results = ctk.CTkFrame(tab, fg_color="transparent")
        results.pack(fill="x", padx=8, pady=6)
        self.exam_picker = ctk.CTkOptionMenu(results, values=["No exams"], width=240)
        self.exam_picker.set("No exams")
        self.result_student = self._student_option(results)
        self.result_marks = self._entry(results, "Marks earned")
        for widget in (self.exam_picker, self.result_student, self.result_marks):
            widget.pack(side="left", padx=4)
        ctk.CTkButton(results, text="Save result", command=self._record_result).pack(side="left", padx=4)
        self.result_tree = self._table(tab,
            ("exam_name", "course", "roll_no", "student_name", "marks", "max_marks", "percentage"),
            (160, 120, 65, 140, 70, 80, 95), 8)

    def _create_exam(self):
        self._run(lambda: self.store.create_exam(
            self.exam_name.get(), self.exam_course.get(), self.exam_date.get(),
            self.exam_max.get(), self.username), "Exam created.")

    def _record_result(self):
        exam_id = self.exam_labels.get(self.exam_picker.get())
        if exam_id is None:
            messagebox.showwarning("Select an exam", "Create an exam first.", parent=self)
            return
        self._run(lambda: self.store.record_exam_result(
            exam_id, self._student_roll(self.result_student), self.result_marks.get(), self.username),
            "Examination result saved.")

    def _build_reports(self, tab):
        row = ctk.CTkFrame(tab, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=14)
        self.report_student = self._student_option(row, 280)
        self.report_student.pack(side="left", padx=4)
        ctk.CTkButton(row, text="Export PDF report card", command=self._export_report).pack(side="left", padx=4)
        self.report_text = ctk.CTkTextbox(tab, height=420)
        self.report_text.pack(fill="both", expand=True, padx=12, pady=12)

    def _export_report(self):
        try:
            roll = self._student_roll(self.report_student)
        except SchoolOperationsError as error:
            messagebox.showerror("Report card", str(error), parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, title="Save report card",
            defaultextension=".pdf", initialfile=f"report_card_{roll}.pdf",
            filetypes=[("PDF files", "*.pdf")])
        if path:
            self._run(lambda: self.store.export_report_card_pdf(roll, path), "PDF report card exported.")

    def _build_audit(self, tab):
        ctk.CTkLabel(tab, text="Administrative activity history",
                     text_color=("gray40", "gray65")).pack(anchor="w", padx=12, pady=(10, 4))
        self.audit_tree = self._table(tab,
            ("created_at", "actor", "action", "entity", "entity_id", "detail"),
            (145, 110, 150, 110, 80, 280))
        ctk.CTkButton(tab, text="Refresh audit log", command=self.refresh_all).pack(
            anchor="w", padx=12, pady=(0, 8))

    def _build_notices(self, tab):
        if self.is_admin:
            form = ctk.CTkFrame(tab, fg_color="transparent")
            form.pack(fill="x", padx=8, pady=8)
            self.notice_to = self._entry(form, "Recipient username or all", "all")
            self.notice_subject = self._entry(form, "Subject")
            self.notice_to.pack(side="left", padx=4)
            self.notice_subject.pack(side="left", padx=4, fill="x", expand=True)
            ctk.CTkButton(form, text="Publish notice", command=self._publish_notice).pack(side="left", padx=4)
            self.notice_body = ctk.CTkTextbox(tab, height=110)
            self.notice_body.pack(fill="x", padx=12, pady=8)
        else:
            ctk.CTkLabel(tab, text="School notices for your staff account",
                         font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=12, pady=12)
            self.notice_body = None
        self.notice_tree = self._table(tab, ("created_at", "subject", "recipient", "actor", "read_at"),
                                       (145, 250, 120, 115, 145))
        ctk.CTkButton(tab, text="Mark selected notice as read",
                      command=self._mark_notice_read).pack(anchor="w", padx=12, pady=(0, 8))

    def _publish_notice(self):
        self._run(lambda: self.store.create_notice(
            self.notice_to.get(), self.notice_subject.get(),
            self.notice_body.get("1.0", "end").strip(), self.username), "Notice published.")

    def _mark_notice_read(self):
        selected = self.notice_tree.selection()
        if selected:
            self._run(lambda: self.store.mark_notice_read(int(selected[0]), self.username),
                      "Notice marked as read.")

    def refresh_all(self):
        self._sync_students()
        for attr in ("att_student", "fin_student", "result_student", "report_student"):
            widget = getattr(self, attr, None)
            if widget is not None:
                values = list(self.student_labels)
                widget.configure(values=values)
                if widget.get() not in values:
                    widget.set(values[0])
        self._fill(self.att_tree, self.store.list_attendance(), lambda row, key: row.get(key, ""))
        day_names = WEEKDAYS
        self._fill(self.tt_tree, self.store.list_timetable(),
                   lambda row, key: day_names[row["weekday"]] if key == "weekday" else row.get(key, ""))
        if self.is_admin:
            self._fill(self.fin_tree, self.store.list_invoices(),
                lambda row, key: f"{row[key]/100:.2f}" if key in
                ("total_cents", "paid_cents", "balance_cents") else row.get(key, ""))
            summary = self.store.fee_summary()
            self.fin_summary.configure(text=(
                f"Invoices: {summary['invoice_count']}   Total: {summary['total_cents']/100:.2f}   "
                f"Received: {summary['paid_cents']/100:.2f}   Outstanding: "
                f"{summary['outstanding_cents']/100:.2f}   Overdue: {summary['overdue_count']}"))
        exams = self.store.list_exams()
        self.exam_labels = {f"{x['name']} — {x['course']} ({x['exam_date']})": x["id"] for x in exams}
        choices = list(self.exam_labels) or ["No exams"]
        self.exam_picker.configure(values=choices)
        self.exam_picker.set(choices[0])
        self._fill(self.exam_tree, exams, lambda row, key: row.get(key, ""))
        self._fill(self.result_tree, self.store.list_exam_results(),
                   lambda row, key: f"{row[key]:.1f}" if key == "percentage" else row.get(key, ""))
        self._fill(self.notice_tree, self.store.list_notices(self.username),
                   lambda row, key: row.get(key, ""))
        if self.is_admin:
            self._fill(self.audit_tree, self.store.audit_events(300),
                       lambda row, key: row.get(key, ""))
        try:
            report = self.store.student_report(self._student_roll(self.report_student))
            self.report_text.delete("1.0", "end")
            self.report_text.insert("end", f"Student: {report['student']['name']}\n"
                f"Roll No: {report['student']['roll_no']}\nCourse: {report['student']['course']}\n\nEXAMINATIONS\n")
            for exam in report["exams"]:
                self.report_text.insert("end", f"• {exam['name']}: {exam['marks']:g}/{exam['max_marks']:g} ({exam['percentage']}%)\n")
            self.report_text.insert("end", f"\nATTENDANCE\n{report['attendance']}\n\nFEES\n")
            for invoice in report["invoices"]:
                balance = invoice["total_cents"] - invoice["paid_cents"]
                self.report_text.insert("end", f"• {invoice['invoice_no']}: outstanding {balance/100:.2f}\n")
        except SchoolOperationsError:
            self.report_text.delete("1.0", "end")
            self.report_text.insert("end", "Add students on the Students page to view report summary.")
