# Face Attendance System (B.Tech AI Project)

A locally-run, Python-only Face Recognition Attendance System.
No external/cloud AI APIs are used anywhere in this project.

## Status: Step 1 of 12 - Project Skeleton + Database Layer

This step only sets up:
- Project folder structure
- Configuration (`app/config.py`)
- SQLite database connection + schema (`app/database/db.py`)
- Automated tests proving the schema/constraints work (`tests/test_database.py`)

Face detection, recognition, liveness, and the GUI are **not** implemented
yet - they arrive in later steps.

## Setup (Windows 11 + VS Code)

See the full instructions in the project chat (Step 1 response), summarized:

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m app.database.db
python -m unittest tests.test_database -v
```

## Tech Stack (planned, full project)

- Python 3.10/3.11
- OpenCV + MediaPipe - face detection & liveness landmarks
- face_recognition (dlib) - face embeddings & matching
- SQLite - local database
- CustomTkinter - GUI
- Matplotlib - dashboard charts
- Pandas + openpyxl - report export

No paid APIs. No cloud services. Everything runs on your machine.
