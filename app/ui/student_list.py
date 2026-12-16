
import customtkinter as ctk
from tkinter import ttk, messagebox
from app.database.db import get_db, init_db


class StudentListWindow(ctk.CTkToplevel):
    def __init__(self, master=None):
        super().__init__(master)

        self.title("Registered Students")
        self.geometry("1050x550")
        self.minsize(800, 450)

        init_db()

        title = ctk.CTkLabel(
            self,
            text="Registered Students",
            font=("Segoe UI", 24, "bold")
        )
        title.pack(pady=(20, 5))

        self.count_label = ctk.CTkLabel(
            self,
            text="Total Students: 0",
            text_color="gray"
        )
        self.count_label.pack(pady=(0, 10))

        table_frame = ctk.CTkFrame(self)
        table_frame.pack(
            fill="both", expand=True, padx=20, pady=10
        )

        columns = (
            "student_id", "name", "roll_number",
            "department", "semester", "email"
        )

        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings"
        )

        headings = {
            "student_id": "Student ID",
            "name": "Full Name",
            "roll_number": "Roll Number",
            "department": "Department",
            "semester": "Semester",
            "email": "Email"
        }

        widths = {
            "student_id": 100,
            "name": 160,
            "roll_number": 100,
            "department": 110,
            "semester": 80,
            "email": 220
        }

        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(
                column,
                width=widths[column],
                minwidth=70,
                anchor="center"
            )

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(
            side="left", fill="both", expand=True
        )
        scrollbar.pack(side="right", fill="y")

        button_frame = ctk.CTkFrame(
            self, fg_color="transparent"
        )
        button_frame.pack(pady=(5, 20))

        ctk.CTkButton(
            button_frame,
            text="Refresh List",
            command=self.load_students
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            button_frame,
            text="Delete Selected Student",
            fg_color="#B91C1C",
            hover_color="#991B1B",
            command=self.delete_student
        ).pack(side="left", padx=8)

        self.load_students()
        self.grab_set()

    def load_students(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        with get_db() as conn:
            students = conn.execute("""
                SELECT student_id, name, roll_number,
                       department, semester, email
                FROM students
                ORDER BY name
            """).fetchall()

        for student in students:
            self.tree.insert(
                "",
                "end",
                values=(
                    student["student_id"],
                    student["name"],
                    student["roll_number"],
                    student["department"],
                    student["semester"],
                    student["email"]
                )
            )

        self.count_label.configure(
            text=f"Total Students: {len(students)}"
        )

    def delete_student(self):
        selected = self.tree.selection()

        if not selected:
            messagebox.showwarning(
                "No Selection",
                "Please select a student first.",
                parent=self
            )
            return

        student = self.tree.item(selected[0], "values")
        student_id = student[0]
        student_name = student[1]

        confirm = messagebox.askyesno(
            "Confirm Deletion",
            f"Delete student {student_name} ({student_id})?\n\n"
            "This will also delete attendance records linked "
            "to this student.",
            parent=self
        )

        if not confirm:
            return

        try:
            with get_db() as conn:
                conn.execute(
                    "DELETE FROM students WHERE student_id = ?",
                    (student_id,)
                )

            self.load_students()

            messagebox.showinfo(
                "Deleted",
                "Student record deleted successfully.",
                parent=self
            )

        except Exception as error:
            messagebox.showerror(
                "Error",
                f"Could not delete the student.\n{error}",
                parent=self
            )


if __name__ == "__main__":
    app = ctk.CTk()
    app.withdraw()
    window = StudentListWindow(app)
    app.mainloop()
