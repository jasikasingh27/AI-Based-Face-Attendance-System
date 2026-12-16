
import customtkinter as ctk
from app.services.auth_service import login_admin
from app.ui.dashboard import DashboardWindow


class LoginWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Face Attendance System - Admin Login")
        self.geometry("420x480")
        self.resizable(False, False)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.configure(fg_color="#111827")

        # Title
        title = ctk.CTkLabel(
            self,
            text="Face Attendance System",
            font=("Segoe UI", 24, "bold")
        )
        title.pack(pady=(45, 10))

        # Subtitle
        subtitle = ctk.CTkLabel(
            self,
            text="Admin Login",
            font=("Segoe UI", 16),
            text_color="#9CA3AF"
        )
        subtitle.pack(pady=10)

        # Username field
        self.username_entry = ctk.CTkEntry(
            self,
            width=300,
            height=40,
            placeholder_text="Enter username"
        )
        self.username_entry.pack(pady=12)

        # Password field
        self.password_entry = ctk.CTkEntry(
            self,
            width=300,
            height=40,
            placeholder_text="Enter password",
            show="*"
        )
        self.password_entry.pack(pady=12)

        # Login button
        login_button = ctk.CTkButton(
            self,
            text="Login",
            width=300,
            height=40,
            command=self.handle_login
        )
        login_button.pack(pady=20)

        # Status message
        self.status_label = ctk.CTkLabel(
            self,
            text="",
            text_color="#FF6B6B"
        )
        self.status_label.pack(pady=5)

        # Press Enter to log in
        self.password_entry.bind(
            "<Return>",
            lambda event: self.handle_login()
        )

        self.username_entry.focus()

    def handle_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        success, message = login_admin(username, password)

        if success:
            self.status_label.configure(
                text="Login successful!",
                text_color="#4ADE80"
            )

            self.update()
            self.withdraw()

            try:
                dashboard = DashboardWindow()
                dashboard.mainloop()
            finally:
                self.destroy()

        else:
            self.status_label.configure(
                text=message,
                text_color="#FF6B6B"
            )


if __name__ == "__main__":
    app = LoginWindow()
    app.mainloop()
