"""
ClassLinker - Classroom Discussion App Backend
FastAPI server with WebSocket support
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException, UploadFile, File, Form, Depends
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
import json
import redis
import sqlite3
import secrets
import hashlib
import os
from pathlib import Path
import uuid
import asyncio
from typing import Dict, List, Set
import openpyxl
from openpyxl.styles import Font, PatternFill

# ============================================
# CONFIGURATION - ADD YOUR ALLOWED IPs HERE
# ============================================
ALLOWED_IPS = [
    "127.0.0.1", 
    
    # Add more IPs below:
    # "192.168.1.10",
    # "192.168.1.11",
    # "10.0.0.5",
]

# Set this to the SHA-256 hash of your admin password before running.
ADMIN_PASSWORD_HASH = ""

# ============================================
# Session Management
# ============================================
active_sessions = {}

async def snapshot_session():
    """Snapshot Redis data every 10 minutes"""
    while True:
        await asyncio.sleep(600)  # 10 minutes
        try:
            session_data = redis_client.get('current_session')
            if session_data:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                with open(f"sessions/snapshot_{timestamp}.json", "w") as f:
                    f.write(session_data)
        except Exception as e:
            print(f"Snapshot error: {e}")

# Lifespan context manager for startup/shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Start the snapshot task
    snapshot_task = asyncio.create_task(snapshot_session())
    yield
    # Shutdown: Cancel the snapshot task
    snapshot_task.cancel()

# ============================================
# Initialize FastAPI App
# ============================================
app = FastAPI(title="ClassLinker API", lifespan=lifespan)

# CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================
# Redis Setup
# ============================================
redis_client = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

# ============================================
# SQLite Setup
# ============================================
def init_db():
    conn = sqlite3.connect('classlinker.db')
    c = conn.cursor()
    
    # Create table if it doesn't exist
    c.execute('''
        CREATE TABLE IF NOT EXISTS students_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            name TEXT,
            roll_no TEXT,
            ip TEXT,
            join_time TIMESTAMP,
            left_time TIMESTAMP
        )
    ''')
    
    # Check if session_id column exists, add it if not (for existing databases)
    c.execute("PRAGMA table_info(students_log)")
    columns = [column[1] for column in c.fetchall()]
    
    if 'session_id' not in columns:
        print("Updating database schema: Adding session_id column...")
        c.execute("ALTER TABLE students_log ADD COLUMN session_id TEXT")
        # Set a default session_id for existing records
        c.execute("UPDATE students_log SET session_id = 'legacy' WHERE session_id IS NULL")
        print("Database schema updated successfully!")
    
    conn.commit()
    conn.close()

init_db()

# Create directories
Path("uploads").mkdir(exist_ok=True)
Path("sessions").mkdir(exist_ok=True)

# ============================================
# WebSocket Connection Manager
# ============================================
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.student_connections: Dict[str, WebSocket] = {}
        self.admin_connections: Set[WebSocket] = set()

    async def connect_student(self, websocket: WebSocket, roll_no: str):
        await websocket.accept()
        self.student_connections[roll_no] = websocket

    async def connect_admin(self, websocket: WebSocket):
        await websocket.accept()
        self.admin_connections.add(websocket)

    def disconnect_student(self, roll_no: str):
        if roll_no in self.student_connections:
            del self.student_connections[roll_no]

    def disconnect_admin(self, websocket: WebSocket):
        if websocket in self.admin_connections:
            self.admin_connections.remove(websocket)

    async def broadcast_to_students(self, message: dict):
        for connection in self.student_connections.values():
            try:
                await connection.send_json(message)
            except:
                pass

    async def broadcast_to_admins(self, message: dict):
        for connection in list(self.admin_connections):
            try:
                await connection.send_json(message)
            except:
                self.admin_connections.remove(connection)

    async def send_to_student(self, roll_no: str, message: dict):
        if roll_no in self.student_connections:
            try:
                await self.student_connections[roll_no].send_json(message)
            except:
                pass

manager = ConnectionManager()

# ============================================
# Helper Functions
# ============================================
active_sessions = {}

def get_session_data():
    data = redis_client.get('current_session')
    if data:
        return json.loads(data)
    # Return completely fresh session data with unique session ID
    session_id = str(uuid.uuid4())
    return {
        "session_id": session_id,
        "students": {},
        "messages": [],
        "tasks": [],
        "shared_media": [],
        "blocked_ips": [],
        "screen_sharing": False,
        "chat_frozen": False,
        "session_started": datetime.now().isoformat()
    }

def save_session_data(data):
    redis_client.set('current_session', json.dumps(data))

def verify_admin_session(session_id: str):
    return redis_client.get(f'admin_session:{session_id}') == 'valid'

def check_ip_allowed(ip: str):
    return ip in ALLOWED_IPS

def get_client_ip(request: Request):
    return request.client.host

# ============================================
# ROUTES - Student Entry
# ============================================
@app.post("/api/student/join")
async def student_join(request: Request, name: str = Form(...), roll_no: str = Form(...)):
    client_ip = get_client_ip(request)
    
    # Check IP whitelist
    if not check_ip_allowed(client_ip):
        raise HTTPException(status_code=403, detail=f"Access Denied: Your system is not part of the classroom network. Your IP: {client_ip}")
    
    session_data = get_session_data()
    
    # Check if blocked
    if client_ip in session_data['blocked_ips']:
        raise HTTPException(status_code=403, detail="You have been blocked from this session.")
    
    # Check if roll number already logged in (in current session only)
    if roll_no in session_data['students']:
        if session_data['students'][roll_no]['active']:
            raise HTTPException(status_code=409, detail="This roll number is already connected.")
    
    # Add student
    join_time = datetime.now().isoformat()
    session_data['students'][roll_no] = {
        "name": name,
        "roll_no": roll_no,
        "ip": client_ip,
        "join_time": join_time,
        "active": True,
        "can_message": True,
        "reported_messages": 0
    }
    save_session_data(session_data)
    
    # Log to SQLite with session_id
    conn = sqlite3.connect('classlinker.db')
    c = conn.cursor()
    c.execute("INSERT INTO students_log (session_id, name, roll_no, ip, join_time) VALUES (?, ?, ?, ?, ?)",
              (session_data['session_id'], name, roll_no, client_ip, join_time))
    conn.commit()
    conn.close()
    
    # Create system message for join
    join_msg = {
        "id": str(uuid.uuid4()),
        "type": "system",
        "message": f"🟢 {name} joined the chat at {datetime.now().strftime('%H:%M')}",
        "timestamp": join_time
    }
    session_data['messages'].append(join_msg)
    save_session_data(session_data)
    
    # Broadcast join to everyone
    await manager.broadcast_to_admins({
        "type": "student_joined",
        "data": session_data['students'][roll_no]
    })
    
    await manager.broadcast_to_students({
        "type": "new_message",
        "data": join_msg
    })
    
    await manager.broadcast_to_admins({
        "type": "new_message",
        "data": join_msg
    })
    
    return {"success": True, "roll_no": roll_no}

# ============================================
# ROUTES - Admin Authentication
# ============================================
@app.post("/api/admin/login")
async def admin_login(password: str = Form(...)):
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    
    if password_hash != ADMIN_PASSWORD_HASH:
        raise HTTPException(status_code=401, detail="Invalid password")
    
    session_id = secrets.token_urlsafe(32)
    redis_client.setex(f'admin_session:{session_id}', 3600, 'valid')
    
    return {"success": True, "session_id": session_id}

@app.post("/api/admin/logout")
async def admin_logout(session_id: str = Form(...)):
    redis_client.delete(f'admin_session:{session_id}')
    return {"success": True}

# ============================================
# ROUTES - Session Data
# ============================================
@app.get("/api/session/data")
async def get_session(session_id: str = None):
    if session_id and not verify_admin_session(session_id):
        raise HTTPException(status_code=401, detail="Invalid session")
    
    return get_session_data()

@app.post("/api/admin/student/toggle-message")
async def toggle_student_message(session_id: str = Form(...), roll_no: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    if roll_no in session_data['students']:
        session_data['students'][roll_no]['can_message'] = not session_data['students'][roll_no]['can_message']
        save_session_data(session_data)
        
        # Notify student
        await manager.send_to_student(roll_no, {
            "type": "message_permission",
            "can_message": session_data['students'][roll_no]['can_message']
        })
    
    return {"success": True}

@app.post("/api/admin/student/kick")
async def kick_student(session_id: str = Form(...), roll_no: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    if roll_no in session_data['students']:
        student = session_data['students'][roll_no]
        student['active'] = False
        session_data['blocked_ips'].append(student['ip'])
        save_session_data(session_data)
        
        # Disconnect student
        await manager.send_to_student(roll_no, {"type": "kicked"})
        manager.disconnect_student(roll_no)
        
        # Update SQLite - mark as left for this session only
        conn = sqlite3.connect('classlinker.db')
        c = conn.cursor()
        c.execute("UPDATE students_log SET left_time = ? WHERE session_id = ? AND roll_no = ? AND left_time IS NULL",
                  (datetime.now().isoformat(), session_data['session_id'], roll_no))
        conn.commit()
        conn.close()
    
    return {"success": True}

@app.post("/api/admin/student/unblock")
async def unblock_student(session_id: str = Form(...), ip: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    if ip in session_data['blocked_ips']:
        session_data['blocked_ips'].remove(ip)
        save_session_data(session_data)
    
    return {"success": True}

# ============================================
# ROUTES - File Upload
# ============================================
@app.post("/api/admin/upload")
async def upload_file(session_id: str = Form(...), file: UploadFile = File(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    # Validate file size (50 MB)
    if file.size and file.size > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 50MB)")
    
    # Save file
    file_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix
    filename = f"{file_id}{ext}"
    filepath = f"uploads/{filename}"
    
    with open(filepath, "wb") as f:
        content = await file.read()
        f.write(content)
    
    # Add to session
    session_data = get_session_data()
    file_data = {
        "id": file_id,
        "filename": file.filename,
        "filepath": filename,
        "type": file.content_type,
        "uploaded_at": datetime.now().isoformat()
    }
    session_data['shared_media'].append(file_data)
    save_session_data(session_data)
    
    # Broadcast to students
    await manager.broadcast_to_students({
        "type": "media_uploaded",
        "data": file_data
    })
    
    return {"success": True, "file": file_data}

@app.get("/api/download/{file_id}")
async def download_file(file_id: str):
    session_data = get_session_data()
    file_data = next((f for f in session_data['shared_media'] if f['id'] == file_id), None)
    
    if not file_data:
        raise HTTPException(status_code=404)
    
    filepath = f"uploads/{file_data['filepath']}"
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404)
    
    return FileResponse(filepath, filename=file_data['filename'], media_type='application/octet-stream')

# ============================================
# ROUTES - Tasks
# ============================================
@app.post("/api/admin/task/add")
async def add_task(session_id: str = Form(...), task: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    task_data = {
        "id": str(uuid.uuid4()),
        "text": task,
        "created_at": datetime.now().isoformat()
    }
    session_data['tasks'].append(task_data)
    save_session_data(session_data)
    
    # Broadcast to students
    await manager.broadcast_to_students({
        "type": "task_added",
        "data": task_data
    })
    
    return {"success": True, "task": task_data}

@app.post("/api/admin/task/delete")
async def delete_task(session_id: str = Form(...), task_id: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    session_data['tasks'] = [t for t in session_data['tasks'] if t['id'] != task_id]
    save_session_data(session_data)
    
    # Broadcast to students
    await manager.broadcast_to_students({
        "type": "task_deleted",
        "task_id": task_id
    })
    
    return {"success": True}

@app.post("/api/admin/chat/freeze")
async def freeze_chat(session_id: str = Form(...), freeze: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    session_data['chat_frozen'] = freeze.lower() == 'true'
    save_session_data(session_data)
    
    # Broadcast to all students
    await manager.broadcast_to_students({
        "type": "chat_frozen",
        "frozen": session_data['chat_frozen']
    })
    
    return {"success": True, "frozen": session_data['chat_frozen']}

# ============================================
# ROUTES - Delete File
# ============================================
@app.post("/api/admin/file/delete")
async def delete_file(session_id: str = Form(...), file_id: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    
    # Find and delete file
    file_data = next((f for f in session_data['shared_media'] if f['id'] == file_id), None)
    if file_data:
        # Delete physical file
        filepath = f"uploads/{file_data['filepath']}"
        if os.path.exists(filepath):
            os.remove(filepath)
        
        # Remove from session
        session_data['shared_media'] = [f for f in session_data['shared_media'] if f['id'] != file_id]
        save_session_data(session_data)
        
        # Broadcast to students
        await manager.broadcast_to_students({
            "type": "file_deleted",
            "file_id": file_id
        })
    
    return {"success": True}

# ============================================
# ROUTES - Delete Message
# ============================================
@app.post("/api/admin/message/delete")
async def delete_message(session_id: str = Form(...), message_id: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    session_data['messages'] = [m for m in session_data['messages'] if m['id'] != message_id]
    save_session_data(session_data)
    
    # Broadcast to students and admins
    await manager.broadcast_to_students({
        "type": "message_deleted",
        "message_id": message_id
    })
    
    await manager.broadcast_to_admins({
        "type": "message_deleted",
        "message_id": message_id
    })
    
    return {"success": True}

# ============================================
# ROUTES - Screen Sharing
# ============================================
@app.post("/api/admin/screen/start")
async def start_screen_share(session_id: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    session_data['screen_sharing'] = True
    save_session_data(session_data)
    
    await manager.broadcast_to_students({
        "type": "screen_sharing_started"
    })
    
    return {"success": True}

@app.post("/api/admin/screen/stop")
async def stop_screen_share(session_id: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    session_data = get_session_data()
    session_data['screen_sharing'] = False
    save_session_data(session_data)
    
    await manager.broadcast_to_students({
        "type": "screen_sharing_stopped"
    })
    
    return {"success": True}

# ============================================
# ROUTES - Session End & Excel Export
# ============================================
@app.post("/api/admin/session/end")
async def end_session(session_id: str = Form(...)):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    # Get current session data for Excel export
    session_data = get_session_data()
    current_session_id = session_data.get('session_id')
    
    # Generate Excel if there are students
    excel_path = None
    excel_filename = None
    
    if session_data.get('students') and current_session_id:
        # Get students from THIS session only
        conn = sqlite3.connect('classlinker.db')
        c = conn.cursor()
        c.execute("""
            SELECT name, roll_no, ip, join_time, left_time 
            FROM students_log 
            WHERE session_id = ? 
            ORDER BY join_time ASC
        """, (current_session_id,))
        rows = c.fetchall()
        
        # Mark any students still active as left
        c.execute("""
            UPDATE students_log 
            SET left_time = ? 
            WHERE session_id = ? AND left_time IS NULL
        """, (datetime.now().isoformat(), current_session_id))
        
        conn.commit()
        conn.close()
        
        if rows:
            # Create Excel workbook
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Attendance"
            
            # Headers
            headers = ["Name", "Roll No", "IP Address", "Join Time", "Left Time"]
            ws.append(headers)
            
            # Style headers
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(start_color="1A73E8", end_color="1A73E8", fill_type="solid")
            
            # Add data rows
            for row in rows:
                # Format timestamps for better readability
                name, roll_no, ip, join_time, left_time = row
                join_formatted = datetime.fromisoformat(join_time).strftime("%Y-%m-%d %H:%M:%S") if join_time else ""
                left_formatted = datetime.fromisoformat(left_time).strftime("%Y-%m-%d %H:%M:%S") if left_time else "Still Active"
                ws.append([name, roll_no, ip, join_formatted, left_formatted])
            
            # Auto-adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[column_letter].width = adjusted_width
            
            # Save with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            excel_filename = f"attendance_{timestamp}.xlsx"
            excel_path = f"sessions/{excel_filename}"
            
            # Ensure sessions directory exists
            Path("sessions").mkdir(exist_ok=True)
            
            wb.save(excel_path)
            print(f"Excel file saved: {excel_path}")
    
    # CLEAR EVERYTHING
    # 1. Clear Redis session data
    redis_client.delete('current_session')
    
    # 2. Clear all admin sessions
    for key in redis_client.scan_iter("admin_session:*"):
        redis_client.delete(key)
    
    # 3. Clear uploaded files
    for file in Path("uploads").glob("*"):
        try:
            file.unlink()
        except Exception as e:
            print(f"Error deleting file: {e}")
    
    # 4. Disconnect all WebSocket connections
    await manager.broadcast_to_students({"type": "session_ended"})
    await manager.broadcast_to_admins({"type": "session_ended"})
    
    # Clear connection manager
    manager.student_connections.clear()
    manager.admin_connections.clear()
    
    return {
        "success": True, 
        "excel_file": excel_filename if excel_filename else None,
        "message": f"Session ended. {len(rows) if excel_path else 0} students recorded."
    }

@app.get("/api/admin/session/download/{filename}")
async def download_session(filename: str, session_id: str):
    if not verify_admin_session(session_id):
        raise HTTPException(status_code=401)
    
    filepath = f"sessions/{filename}"
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404)
    
    return FileResponse(filepath, filename=filename, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

# ============================================
# WebSocket - Students
# ============================================
@app.websocket("/ws/student/{roll_no}")
async def websocket_student(websocket: WebSocket, roll_no: str):
    await manager.connect_student(websocket, roll_no)
    
    try:
        # Send current session state
        session_data = get_session_data()
        await websocket.send_json({
            "type": "init",
            "data": {
                "messages": session_data['messages'],
                "tasks": session_data['tasks'],
                "shared_media": session_data['shared_media'],
                "screen_sharing": session_data.get('screen_sharing', False)
            }
        })
        
        while True:
            data = await websocket.receive_json()
            
            if data['type'] == 'message':
                session_data = get_session_data()
                
                # Check if chat is frozen
                if session_data.get('chat_frozen', False):
                    await websocket.send_json({
                        "type": "error",
                        "message": "Chat is currently frozen by the teacher"
                    })
                    continue
                
                # Check if student can message
                if roll_no in session_data['students'] and session_data['students'][roll_no]['can_message']:
                    message_data = {
                        "id": str(uuid.uuid4()),
                        "roll_no": roll_no,
                        "name": session_data['students'][roll_no]['name'],
                        "message": data['message'],
                        "timestamp": datetime.now().isoformat(),
                        "replies": [],
                        "reactions": {},
                        "reports": []
                    }
                    session_data['messages'].append(message_data)
                    save_session_data(session_data)
                    
                    # Broadcast to all
                    await manager.broadcast_to_students({
                        "type": "new_message",
                        "data": message_data
                    })
                    await manager.broadcast_to_admins({
                        "type": "new_message",
                        "data": message_data
                    })
            
            elif data['type'] == 'reaction':
                session_data = get_session_data()
                msg_id = data['message_id']
                emoji = data['emoji']
                
                for msg in session_data['messages']:
                    if msg['id'] == msg_id:
                        msg['reactions'][roll_no] = emoji
                        save_session_data(session_data)
                        
                        await manager.broadcast_to_students({
                            "type": "reaction_updated",
                            "message_id": msg_id,
                            "reactions": msg['reactions']
                        })
                        break
            
            elif data['type'] == 'report':
                session_data = get_session_data()
                msg_id = data['message_id']
                
                for msg in session_data['messages']:
                    if msg['id'] == msg_id:
                        if 'reports' not in msg:
                            msg['reports'] = []
                        if roll_no not in msg['reports']:
                            msg['reports'].append(roll_no)
                            
                            # Increment reported_messages count for the message sender
                            if msg['roll_no'] in session_data['students']:
                                if 'reported_messages' not in session_data['students'][msg['roll_no']]:
                                    session_data['students'][msg['roll_no']]['reported_messages'] = 0
                                session_data['students'][msg['roll_no']]['reported_messages'] += 1
                        
                        save_session_data(session_data)
                        
                        await manager.broadcast_to_admins({
                            "type": "message_reported",
                            "message_id": msg_id,
                            "reported_by": roll_no,
                            "message": msg,
                            "student_roll_no": msg['roll_no']
                        })
                        break
    
    except WebSocketDisconnect:
        manager.disconnect_student(roll_no)
        session_data = get_session_data()
        if roll_no in session_data['students']:
            session_data['students'][roll_no]['active'] = False
            
            # Create system message for leave
            leave_msg = {
                "id": str(uuid.uuid4()),
                "type": "system",
                "message": f"🔴 {session_data['students'][roll_no]['name']} left the chat at {datetime.now().strftime('%H:%M')}",
                "timestamp": datetime.now().isoformat()
            }
            session_data['messages'].append(leave_msg)
            save_session_data(session_data)
            
            # Broadcast leave message
            await manager.broadcast_to_students({
                "type": "new_message",
                "data": leave_msg
            })
            await manager.broadcast_to_admins({
                "type": "new_message",
                "data": leave_msg
            })

# ============================================
# WebSocket - Admin
# ============================================
@app.websocket("/ws/admin/{session_id}")
async def websocket_admin(websocket: WebSocket, session_id: str):
    if not verify_admin_session(session_id):
        await websocket.close()
        return
    
    await manager.connect_admin(websocket)
    
    try:
        # Send current session state
        session_data = get_session_data()
        await websocket.send_json({
            "type": "init",
            "data": session_data
        })
        
        while True:
            data = await websocket.receive_json()
            
            if data['type'] == 'teacher_message':
                message_data = {
                    "id": str(uuid.uuid4()),
                    "roll_no": "TEACHER",
                    "name": "Teacher",
                    "message": data['message'],
                    "timestamp": datetime.now().isoformat(),
                    "replies": [],
                    "reactions": {},
                    "reports": []
                }
                session_data = get_session_data()
                session_data['messages'].append(message_data)
                save_session_data(session_data)
                
                await manager.broadcast_to_students({
                    "type": "new_message",
                    "data": message_data
                })
                await manager.broadcast_to_admins({
                    "type": "new_message",
                    "data": message_data
                })
    
    except WebSocketDisconnect:
        manager.disconnect_admin(websocket)

# ============================================
# WebRTC Signaling
# ============================================
class WebRTCManager:
    def __init__(self):
        self.teacher_connection = None
        self.student_connections = {}
        self.current_offer = None

    async def set_teacher(self, websocket):
        self.teacher_connection = websocket

    async def add_student(self, roll_no, websocket):
        self.student_connections[roll_no] = websocket

    async def remove_student(self, roll_no):
        if roll_no in self.student_connections:
            del self.student_connections[roll_no]

    async def broadcast_offer(self, offer_data):
        self.current_offer = offer_data
        for ws in self.student_connections.values():
            try:
                await ws.send_json({
                    "type": "webrtc_offer",
                    "offer": offer_data
                })
            except:
                pass

    async def send_to_teacher(self, data):
        if self.teacher_connection:
            try:
                await self.teacher_connection.send_json(data)
            except:
                pass

webrtc_manager = WebRTCManager()

@app.websocket("/ws/webrtc/teacher")
async def webrtc_teacher(websocket: WebSocket):
    await websocket.accept()
    await webrtc_manager.set_teacher(websocket)
    
    try:
        while True:
            data = await websocket.receive_json()
            
            if data['type'] == 'offer':
                # Broadcast offer to all students
                await webrtc_manager.broadcast_offer(data['offer'])
            elif data['type'] == 'ice_candidate':
                # Broadcast ICE candidate to all students
                for ws in webrtc_manager.student_connections.values():
                    try:
                        await ws.send_json({
                            "type": "ice_candidate",
                            "candidate": data['candidate']
                        })
                    except:
                        pass
    except WebSocketDisconnect:
        webrtc_manager.teacher_connection = None

@app.websocket("/ws/webrtc/student/{roll_no}")
async def webrtc_student(websocket: WebSocket, roll_no: str):
    await websocket.accept()
    await webrtc_manager.add_student(roll_no, websocket)
    
    # Send current offer if available
    if webrtc_manager.current_offer:
        await websocket.send_json({
            "type": "webrtc_offer",
            "offer": webrtc_manager.current_offer
        })
    
    try:
        while True:
            data = await websocket.receive_json()
            
            if data['type'] == 'answer':
                # Forward answer to teacher
                await webrtc_manager.send_to_teacher({
                    "type": "answer",
                    "answer": data['answer'],
                    "from": roll_no
                })
            elif data['type'] == 'ice_candidate':
                # Forward ICE candidate to teacher
                await webrtc_manager.send_to_teacher({
                    "type": "ice_candidate",
                    "candidate": data['candidate'],
                    "from": roll_no
                })
    except WebSocketDisconnect:
        await webrtc_manager.remove_student(roll_no)

# ============================================
# Run Server
# ============================================


import subprocess
import sys
import time
import os
import uvicorn

def start_redis():
    redis_path = os.path.join(
        sys._MEIPASS if hasattr(sys, "_MEIPASS") else os.getcwd(),
        "redis",
        "redis-server.exe"
    )
    return subprocess.Popen([redis_path], shell=True)

def start_http_server():

    python_exe = sys.executable

    if getattr(sys, "frozen", False):
        python_exe = "python"

    return subprocess.Popen(
        [python_exe, "-m", "http.server", "3000", "--directory", "web"]
    )

if __name__ == "__main__":
    redis_proc = start_redis()
    time.sleep(1)

    http_proc = start_http_server()
    time.sleep(1)

    try:
        uvicorn.run(app, host="0.0.0.0", port=8000)
    finally:
        redis_proc.terminate()
        http_proc.terminate()
    