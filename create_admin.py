
from app.database.db import init_db
from app.services.auth_service import register_admin


if __name__ == "__main__":
    init_db()

    username = input("Create admin username: ").strip()
    password = input("Create admin password (minimum 8 characters): ")

    success, message = register_admin(username, password)
    print(message)
