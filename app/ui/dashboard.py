
import customtkinter as ctk
from app.ui.student_window import StudentWindow
from app.ui.student_list import StudentListWindow


class DashboardWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Face Attendance System - Dashboard")
        self.geometry("900x650")
        self.minsize(800, 550)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(self, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Face Attendance System",
            font=("Segoe UI", 25, "bold")
        ).grid(row=0, column=0, padx=25, pady=20, sticky="w")

        ctk.CTkLabel(
            self,
            text="Welcome, Admin!",
            font=("Segoe UI", 23, "bold")
        ).grid(row=1, column=0, pady=(20, 5))

        ctk.CTkLabel(
            self,
            text="Manage students and track attendance from one place.",
            font=("Segoe UI", 14),
            text_color="gray"
        ).grid(row=2, column=0, pady=(0, 10))

        cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        cards_frame.grid(
            row=3, column=0, padx=30, pady=5, sticky="ew"
        )
        cards_frame.grid_columnconfigure((0, 1), weight=1)

        self.create_card(
            cards_frame, 0, 0,
            "Manage Students",
            "Register new students",
            "Register Student",
            self.open_students
        )

        self.create_card(
            cards_frame, 0, 1,
            "Student List",
            "View registered student records",
            "View Students",
            self.open_student_list
        )

        self.create_card(
            cards_frame, 1, 0,
            "Face Attendance",
            "Recognize students using the webcam"
        )

        self.create_card(
            cards_frame, 1, 1,
            "Attendance Records",
            "View daily attendance records"
        )

        ctk.CTkLabel(
            self,
            text="AI-Based Face Recognition Attendance System",
            text_color="gray"
        ).grid(row=4, column=0, pady=15)

    def create_card(
        self, parent, row, column,
        heading, detail, button_text=None, command=None
    ):
        card = ctk.CTkFrame(parent, corner_radius=12)
        card.grid(
            row=row, column=column,
            padx=10, pady=10, sticky="nsew"
        )

        ctk.CTkLabel(
            card,
            text=heading,
            font=("Segoe UI", 18, "bold")
        ).pack(padx=15, pady=(18, 5))

        ctk.CTkLabel(
            card,
            text=detail,
            font=("Segoe UI", 12),
            text_color="gray",
            wraplength=300
        ).pack(padx=15, pady=5)

        if button_text and command:
            ctk.CTkButton(
                card,
                text=button_text,
                command=command
            ).pack(padx=20, pady=(8, 18))

    def open_students(self):
        StudentWindow(self)

    def open_student_list(self):
        StudentListWindow(self)


if __name__ == "__main__":
    app = DashboardWindow()
    app.mainloop()
