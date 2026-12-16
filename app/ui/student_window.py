
import customtkinter as ctk
from tkinter import messagebox

from app.database.db import get_db, init_db
from app.ai.face_enrollment import capture_face_embedding


class StudentWindow(ctk.CTkToplevel):

    def __init__(self, master=None):
        super().__init__(master)

        self.title("Manage Students")
        self.geometry("700x650")
        self.minsize(600, 600)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        init_db()

        # Window title
        title = ctk.CTkLabel(
            self,
            text="Manage Students",
            font=("Segoe UI", 25, "bold")
        )
        title.grid(
            row=0,
            column=0,
            pady=(20, 10)
        )

        # Student details form
        form = ctk.CTkScrollableFrame(
            self,
            label_text="Student Details"
        )
        form.grid(
            row=1,
            column=0,
            padx=25,
            pady=10,
            sticky="nsew"
        )

        form.grid_columnconfigure(0, weight=1)

        self.fields = {}

        field_names = [
            ("student_id", "Student ID"),
            ("name", "Full Name"),
            ("roll_number", "Roll Number"),
            ("department", "Department"),
            ("semester", "Semester (number)"),
            ("email", "Email"),
            ("phone", "Phone (optional)")
        ]

        # Create input fields
        for index, (key, label) in enumerate(field_names):

            ctk.CTkLabel(
                form,
                text=label,
                anchor="w"
            ).grid(
                row=index * 2,
                column=0,
                padx=15,
                pady=(8, 2),
                sticky="ew"
            )

            entry = ctk.CTkEntry(
                form,
                height=36,
                placeholder_text=f"Enter {label.lower()}"
            )

            entry.grid(
                row=index * 2 + 1,
                column=0,
                padx=15,
                pady=(0, 5),
                sticky="ew"
            )

            self.fields[key] = entry

        # Button frame
        button_frame = ctk.CTkFrame(self)

        button_frame.grid(
            row=2,
            column=0,
            padx=25,
            pady=12,
            sticky="ew"
        )

        button_frame.grid_columnconfigure(0, weight=1)
        button_frame.grid_columnconfigure(1, weight=1)

        # Save Student button
        save_button = ctk.CTkButton(
            button_frame,
            text="Save Student",
            height=45,
            command=self.save_student
        )

        save_button.grid(
            row=0,
            column=0,
            padx=5,
            pady=5,
            sticky="ew"
        )

        # Register Face button
        enroll_button = ctk.CTkButton(
            button_frame,
            text="Register Face",
            height=45,
            command=self.enroll_face,
            fg_color="#16803C",
            hover_color="#11632F"
        )

        enroll_button.grid(
            row=0,
            column=1,
            padx=5,
            pady=5,
            sticky="ew"
        )

        self.grab_set()

    # ----------------------------------
    # SAVE STUDENT DETAILS
    # ----------------------------------

    def save_student(self):

        values = {
            key: entry.get().strip()
            for key, entry in self.fields.items()
        }

        required = [
            "student_id",
            "name",
            "roll_number",
            "department",
            "semester",
            "email"
        ]

        if any(not values[key] for key in required):

            messagebox.showerror(
                "Missing Details",
                "Please fill in all required fields.",
                parent=self
            )
            return

        # Validate semester
        try:
            semester = int(values["semester"])

            if semester < 1:
                raise ValueError

        except ValueError:

            messagebox.showerror(
                "Invalid Semester",
                "Semester must be a positive whole number.",
                parent=self
            )
            return

        # Save student in database
        try:

            with get_db() as conn:

                conn.execute(
                    """
                    INSERT INTO students
                    (
                        student_id,
                        name,
                        roll_number,
                        department,
                        semester,
                        email,
                        phone
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        values["student_id"],
                        values["name"],
                        values["roll_number"],
                        values["department"],
                        semester,
                        values["email"],
                        values["phone"] or None
                    )
                )

            messagebox.showinfo(
                "Success",
                "Student registered successfully!\n\n"
                "Now you can register the student's face.",
                parent=self
            )

            # Keep Student ID for face enrollment.
            # Clear the other fields.
            for key, entry in self.fields.items():

                if key != "student_id":
                    entry.delete(0, "end")

        except Exception as error:

            messagebox.showerror(
                "Could Not Save Student",
                "The student could not be saved.\n"
                "Check that the Student ID, Roll Number "
                "and Email are unique.\n\n"
                f"Details: {error}",
                parent=self
            )

    # ----------------------------------
    # FACE ENROLLMENT
    # ----------------------------------

    def enroll_face(self):

        student_id = self.fields["student_id"].get().strip()

        if not student_id:

            messagebox.showerror(
                "Missing Student ID",
                "Please enter the Student ID first.",
                parent=self
            )
            return

        try:

            # Check whether student exists
            with get_db() as conn:

                student = conn.execute(
                    """
                    SELECT student_id, name, face_embedding
                    FROM students
                    WHERE student_id = ?
                    """,
                    (student_id,)
                ).fetchone()

            if student is None:

                messagebox.showerror(
                    "Student Not Found",
                    "Please save the student details first.",
                    parent=self
                )
                return

            # Ask before opening webcam
            start = messagebox.askyesno(
                "Face Enrollment",
                f"Register face for {student['name']}?\n\n"
                "Make sure only one person is visible.\n"
                "Look directly at the webcam.\n\n"
                "Five face samples will be captured.",
                parent=self
            )

            if not start:
                return

            # Capture face embedding
            embedding_bytes = capture_face_embedding()

            if embedding_bytes is None:

                messagebox.showinfo(
                    "Cancelled",
                    "Face enrollment was cancelled.",
                    parent=self
                )
                return

            # Save embedding in database
            with get_db() as conn:

                conn.execute(
                    """
                    UPDATE students
                    SET face_embedding = ?
                    WHERE student_id = ?
                    """,
                    (embedding_bytes, student_id)
                )

            messagebox.showinfo(
                "Success",
                f"Face registered successfully for "
                f"{student['name']}!\n\n"
                "Face embedding saved in the database.",
                parent=self
            )

        except Exception as error:

            messagebox.showerror(
                "Face Enrollment Failed",
                f"Could not register the face.\n\n"
                f"Details: {error}",
                parent=self
            )


# ----------------------------------
# TEST WINDOW
# ----------------------------------

if __name__ == "__main__":

    app = ctk.CTk()
    app.withdraw()

    window = StudentWindow(app)

    app.mainloop()
