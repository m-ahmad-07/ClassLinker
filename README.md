# ClassLinker

ClassLinker is a real-time classroom coordination app for university labs. It gives instructors a live view of student attendance and tools to coordinate a class, while students can join from approved lab computers using their name and roll number.

The app includes live classroom chat, shared files and media, class tasks, student moderation, attendance logging with Excel export, and optional teacher screen sharing. It uses FastAPI and WebSockets for the service, Redis for live session state, and SQLite for attendance records.

## Features

- Student access controlled by an IP allowlist
- Teacher sign-in and live student management
- Real-time classroom messaging
- Shared files, media, and class tasks
- Attendance history and downloadable Excel reports
- Optional teacher screen sharing

## Requirements

- Windows (the included Redis server is a Windows build)
- Python 3.8 or newer
- The Python packages in [`requirements.txt`](requirements.txt)

The standalone classroom page is served by Python on port `3000`. The FastAPI service uses port `8000`, and the bundled Redis server uses its default local port `6379`.

The launcher serves the standalone page in `web/`; the separate React source in `frontend/` is not required to run this setup.

## Setup and run

1. Install the Python dependencies from the project root:

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Open `main.py` and configure `ALLOWED_IPS` with the fixed IP addresses of the computers that may join. Keep `127.0.0.1` if you also want to test locally.

3. Set `ADMIN_PASSWORD_HASH` to the SHA-256 hash of a strong teacher password. For example, replace the empty value with:

   ```python
   hashlib.sha256("replace-with-a-strong-password".encode()).hexdigest()
   ```

   Do not publish a real password or its hash in a public commit. The empty default intentionally prevents admin sign-in until you configure it.

4. From the project root, start the application and leave the terminal open while the class is in session:

   ```powershell
   python main.py
   ```

5. Open **http://localhost:3000** in a browser. Other approved computers can use the host computer's network address on port `3000`.

The `main.py` process starts the bundled Redis server, the classroom page server, and the FastAPI service. Stop the application with `Ctrl+C`.

## Data and network notes

Attendance records are stored in the local `classlinker.db` SQLite database. Uploaded files and session snapshots are kept in the local `uploads/` and `sessions/` directories. These runtime files are excluded from Git.

This project is intended for a trusted university network. Configure the IP allowlist and a strong admin password before use; do not expose the services directly to the public internet.

## Screenshots

The sample student details and local address shown below have been replaced for privacy.

### Student entry

![ClassLinker student entry screen](docs/screenshots/student-entry.png)

### Student classroom

![ClassLinker student chat screen](docs/screenshots/student-classroom.png)

### Teacher dashboard

![ClassLinker teacher dashboard](docs/screenshots/teacher-dashboard.png)
