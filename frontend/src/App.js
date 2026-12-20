import React, { useState, useEffect, useRef } from 'react';
import { Send, Upload, CheckSquare, Square, Download, Video, Users, MessageSquare, FileText, AlertCircle, X, Flag } from 'lucide-react';

// API Configuration
const API_URL = 'http://localhost:8000';
const WS_URL = 'ws://localhost:8000';

// Main App Component
export default function ClassLinker() {
  const [view, setView] = useState('entry');
  const [userType, setUserType] = useState(null);
  const [userData, setUserData] = useState(null);

  return (
    <div className="min-h-screen bg-gray-50">
      {view === 'entry' && <EntryPage onEntry={(type, data) => {
        setView('dashboard');
        setUserType(type);
        setUserData(data);
      }} />}
      {view === 'dashboard' && userType === 'student' && <StudentDashboard userData={userData} />}
      {view === 'dashboard' && userType === 'admin' && <AdminDashboard userData={userData} />}
    </div>
  );
}

// Entry Page Component
function EntryPage({ onEntry }) {
  const [isAdmin, setIsAdmin] = useState(false);
  const [name, setName] = useState('');
  const [rollNo, setRollNo] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleStudentJoin = async () => {
    if (!name.trim() || !rollNo.trim()) {
      setError('Please fill in all fields');
      return;
    }

    setError('');
    setLoading(true);

    try {
      const formData = new FormData();
      formData.append('name', name);
      formData.append('roll_no', rollNo);

      const res = await fetch(`${API_URL}/api/student/join`, {
        method: 'POST',
        body: formData
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || 'Failed to join');
      }

      onEntry('student', { name, roll_no: rollNo });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleAdminLogin = async () => {
    if (!password.trim()) {
      setError('Please enter password');
      return;
    }

    setError('');
    setLoading(true);

    try {
      const formData = new FormData();
      formData.append('password', password);

      const res = await fetch(`${API_URL}/api/admin/login`, {
        method: 'POST',
        body: formData
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || 'Failed to login');
      }

      onEntry('admin', { session_id: data.session_id });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-gray-900 mb-2">ClassLinker</h1>
          <p className="text-gray-600">Classroom Discussion Platform</p>
        </div>

        <div className="bg-white rounded-2xl shadow-md p-8">
          <div className="flex gap-2 mb-6">
            <button
              onClick={() => setIsAdmin(false)}
              className={`flex-1 py-2 rounded-lg transition-all ${!isAdmin ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-700'}`}
            >
              Student
            </button>
            <button
              onClick={() => setIsAdmin(true)}
              className={`flex-1 py-2 rounded-lg transition-all ${isAdmin ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-700'}`}
            >
              Teacher
            </button>
          </div>

          {error && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
              {error}
            </div>
          )}

          {!isAdmin ? (
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleStudentJoin()}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Roll Number</label>
                <input
                  type="text"
                  value={rollNo}
                  onChange={(e) => setRollNo(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleStudentJoin()}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <button
                onClick={handleStudentJoin}
                disabled={loading}
                className="w-full py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-all disabled:opacity-50"
              >
                {loading ? 'Joining...' : 'Join Class'}
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleAdminLogin()}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <button
                onClick={handleAdminLogin}
                disabled={loading}
                className="w-full py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-all disabled:opacity-50"
              >
                {loading ? 'Logging in...' : 'Login'}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// Student Dashboard
function StudentDashboard({ userData }) {
  const [activeTab, setActiveTab] = useState('chat');
  const [messages, setMessages] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [media, setMedia] = useState([]);
  const [newMessage, setNewMessage] = useState('');
  const [canMessage, setCanMessage] = useState(true);
  const [screenSharing, setScreenSharing] = useState(false);
  const [statusMessage, setStatusMessage] = useState('Connected to ClassLinker Server');
  const [completedTasks, setCompletedTasks] = useState(new Set());
  const wsRef = useRef(null);

  useEffect(() => {
    // Load completed tasks
    const saved = localStorage.getItem(`tasks_${userData.roll_no}`);
    if (saved) {
      setCompletedTasks(new Set(JSON.parse(saved)));
    }

    // Connect WebSocket
    const ws = new WebSocket(`${WS_URL}/ws/student/${userData.roll_no}`);
    wsRef.current = ws;

    ws.onopen = () => {
      showStatus('Connected to ClassLinker Server', 'success');
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.type === 'init') {
        setMessages(data.data.messages);
        setTasks(data.data.tasks);
        setMedia(data.data.shared_media);
        setScreenSharing(data.data.screen_sharing);
      } else if (data.type === 'new_message') {
        setMessages(prev => [...prev, data.data]);
      } else if (data.type === 'task_added') {
        setTasks(prev => [...prev, data.data]);
        showStatus('Task List Updated', 'info');
      } else if (data.type === 'media_uploaded') {
        setMedia(prev => [...prev, data.data]);
        showStatus('New Material Shared', 'info');
      } else if (data.type === 'screen_sharing_started') {
        setScreenSharing(true);
        showStatus('Screen Sharing Active', 'info');
      } else if (data.type === 'screen_sharing_stopped') {
        setScreenSharing(false);
      } else if (data.type === 'message_permission') {
        setCanMessage(data.can_message);
        showStatus(data.can_message ? 'Messaging enabled' : 'Messaging disabled', 'info');
      } else if (data.type === 'kicked') {
        alert('You have been removed from the session');
        window.location.reload();
      } else if (data.type === 'session_ended') {
        alert('Session has ended');
        window.location.reload();
      } else if (data.type === 'reaction_updated') {
        setMessages(prev => prev.map(msg =>
          msg.id === data.message_id ? { ...msg, reactions: data.reactions } : msg
        ));
      }
    };

    return () => ws.close();
  }, [userData.roll_no]);

  const showStatus = (message, type) => {
    setStatusMessage(message);
    setTimeout(() => setStatusMessage('Connected to ClassLinker Server'), 5000);
  };

  const sendMessage = () => {
    if (!newMessage.trim() || !canMessage) return;
    
    wsRef.current.send(JSON.stringify({
      type: 'message',
      message: newMessage
    }));
    setNewMessage('');
  };

  const toggleReaction = (messageId, emoji) => {
    wsRef.current.send(JSON.stringify({
      type: 'reaction',
      message_id: messageId,
      emoji: emoji
    }));
  };

  const reportMessage = (messageId) => {
    if (window.confirm('Report this message to the teacher?')) {
      wsRef.current.send(JSON.stringify({
        type: 'report',
        message_id: messageId
      }));
      alert('Message reported');
    }
  };

  const toggleTask = (taskId) => {
    const newCompleted = new Set(completedTasks);
    if (newCompleted.has(taskId)) {
      newCompleted.delete(taskId);
    } else {
      newCompleted.add(taskId);
    }
    setCompletedTasks(newCompleted);
    localStorage.setItem(`tasks_${userData.roll_no}`, JSON.stringify([...newCompleted]));
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <div className="bg-white shadow-sm">
        <div className="max-w-6xl mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">ClassLinker</h1>
              <p className="text-sm text-gray-600">{userData.name} • Roll No: {userData.roll_no}</p>
            </div>
            <div className="text-right">
              <div className={`inline-block px-3 py-1 rounded-full text-sm ${
                statusMessage.includes('Connected') ? 'bg-green-100 text-green-700' :
                'bg-blue-100 text-blue-700'
              }`}>
                {statusMessage}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Screen Sharing Banner */}
      {screenSharing && (
        <div className="bg-blue-600 text-white py-2 px-4 text-center">
          <Video className="inline w-4 h-4 mr-2" />
          Teacher is sharing the screen.
          <a href="/screen-view" target="_blank" className="ml-2 underline font-medium">
            Click here to view
          </a>
        </div>
      )}

      {/* Tabs */}
      <div className="bg-white border-b">
        <div className="max-w-6xl mx-auto px-4">
          <div className="flex gap-1">
            <button
              onClick={() => setActiveTab('chat')}
              className={`px-6 py-3 font-medium transition-all ${
                activeTab === 'chat'
                  ? 'text-blue-600 border-b-2 border-blue-600'
                  : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              <MessageSquare className="inline w-4 h-4 mr-2" />
              Chat
            </button>
            <button
              onClick={() => setActiveTab('media')}
              className={`px-6 py-3 font-medium transition-all ${
                activeTab === 'media'
                  ? 'text-blue-600 border-b-2 border-blue-600'
                  : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              <FileText className="inline w-4 h-4 mr-2" />
              Shared Media
            </button>
            <button
              onClick={() => setActiveTab('tasks')}
              className={`px-6 py-3 font-medium transition-all ${
                activeTab === 'tasks'
                  ? 'text-blue-600 border-b-2 border-blue-600'
                  : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              <CheckSquare className="inline w-4 h-4 mr-2" />
              Tasks {tasks.length > 0 && `(${tasks.length})`}
            </button>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 max-w-6xl mx-auto w-full p-4">
        {activeTab === 'chat' && (
          <div className="h-full flex flex-col">
            <div className="flex-1 overflow-y-auto space-y-3 mb-4">
              {messages.map(msg => (
                <div key={msg.id} className={`bg-white rounded-2xl shadow-md p-4 ${
                  msg.roll_no === 'TEACHER' ? 'border-l-4 border-blue-600' : ''
                }`}>
                  <div className="flex items-start justify-between mb-2">
                    <div>
                      <span className="font-medium text-gray-900">
                        {msg.roll_no === 'TEACHER' ? '👨‍🏫 Teacher' : msg.name}
                      </span>
                      {msg.roll_no !== 'TEACHER' && (
                        <span className="ml-2 text-sm text-gray-500">({msg.roll_no})</span>
                      )}
                    </div>
                    <span className="text-xs text-gray-400">
                      {new Date(msg.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="text-gray-700 mb-2">{msg.message}</p>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => toggleReaction(msg.id, '👍')}
                      className="px-2 py-1 rounded-lg text-sm bg-gray-100 hover:bg-gray-200"
                    >
                      👍 {Object.values(msg.reactions || {}).filter(r => r === '👍').length}
                    </button>
                    {msg.roll_no !== userData.roll_no && msg.roll_no !== 'TEACHER' && (
                      <button
                        onClick={() => reportMessage(msg.id)}
                        className="ml-auto text-xs text-gray-500 hover:text-red-600"
                      >
                        <Flag className="w-3 h-3 inline mr-1" />
                        Report
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={newMessage}
                onChange={(e) => setNewMessage(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
                placeholder={canMessage ? "Type a message..." : "Messaging disabled"}
                disabled={!canMessage}
                className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:bg-gray-100"
              />
              <button
                onClick={sendMessage}
                disabled={!canMessage || !newMessage.trim()}
                className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
              >
                <Send className="w-5 h-5" />
              </button>
            </div>
          </div>
        )}

        {activeTab === 'media' && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {media.length === 0 ? (
              <div className="col-span-full text-center py-12 text-gray-500">
                No materials shared yet
              </div>
            ) : (
              media.map(file => (
                <div key={file.id} className="bg-white rounded-2xl shadow-md p-4">
                  <div className="flex items-start gap-3">
                    <FileText className="w-8 h-8 text-blue-600 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <h3 className="font-medium text-gray-900 truncate">{file.filename}</h3>
                      <p className="text-xs text-gray-500">
                        {new Date(file.uploaded_at).toLocaleString()}
                      </p>
                      <a
                        href={`${API_URL}/api/download/${file.id}`}
                        download
                        className="mt-2 inline-flex items-center px-3 py-1 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700"
                      >
                        <Download className="w-3 h-3 mr-1" />
                        Download
                      </a>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === 'tasks' && (
          <div className="space-y-3">
            {tasks.length === 0 ? (
              <div className="text-center py-12 text-gray-500">
                No tasks assigned yet
              </div>
            ) : (
              tasks.map(task => (
                <div key={task.id} className="bg-white rounded-2xl shadow-md p-4">
                  <div className="flex items-start gap-3">
                    <button
                      onClick={() => toggleTask(task.id)}
                      className="mt-1 flex-shrink-0"
                    >
                      {completedTasks.has(task.id) ? (
                        <CheckSquare className="w-6 h-6 text-green-600" />
                      ) : (
                        <Square className="w-6 h-6 text-gray-400" />
                      )}
                    </button>
                    <div className="flex-1">
                      <p className={`text-gray-900 ${completedTasks.has(task.id) ? 'line-through text-gray-500' : ''}`}>
                        {task.text}
                      </p>
                      <p className="text-xs text-gray-500 mt-1">
                        Added: {new Date(task.created_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// Admin Dashboard
function AdminDashboard({ userData }) {
  const [activeSection, setActiveSection] = useState('overview');
  const [sessionData, setSessionData] = useState(null);
  const [messages, setMessages] = useState([]);
  const [teacherMessage, setTeacherMessage] = useState('');
  const [newTask, setNewTask] = useState('');
  const wsRef = useRef(null);

  useEffect(() => {
    // Request notification permission
    if (Notification.permission === 'default') {
      Notification.requestPermission();
    }

    // Fetch initial data
    fetch(`${API_URL}/api/session/data?session_id=${userData.session_id}`)
      .then(r => r.json())
      .then(data => {
        setSessionData(data);
        setMessages(data.messages);
      });

    // Connect WebSocket
    const ws = new WebSocket(`${WS_URL}/ws/admin/${userData.session_id}`);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.type === 'init') {
        setSessionData(data.data);
        setMessages(data.data.messages);
      } else if (data.type === 'new_message') {
        setMessages(prev => [...prev, data.data]);
      } else if (data.type === 'student_joined') {
        setSessionData(prev => ({
          ...prev,
          students: { ...prev.students, [data.data.roll_no]: data.data }
        }));
      } else if (data.type === 'message_reported') {
        if (Notification.permission === 'granted') {
          new Notification(`New report from ${data.reported_by}`, {
            body: `Message: "${data.message.message.substring(0, 50)}..."`,
            icon: '/icon.png'
          });
        }
      }
    };

    return () => ws.close();
  }, [userData.session_id]);

  const sendTeacherMessage = () => {
    if (!teacherMessage.trim()) return;
    
    wsRef.current.send(JSON.stringify({
      type: 'teacher_message',
      message: teacherMessage
    }));
    setTeacherMessage('');
  };

  const toggleStudentMessaging = async (rollNo) => {
    const formData = new FormData();
    formData.append('session_id', userData.session_id);
    formData.append('roll_no', rollNo);

    await fetch(`${API_URL}/api/admin/student/toggle-message`, {
      method: 'POST',
      body: formData
    });

    // Refresh data
    const res = await fetch(`${API_URL}/api/session/data?session_id=${userData.session_id}`);
    const data = await res.json();
    setSessionData(data);
  };

  const kickStudent = async (rollNo) => {
    if (!window.confirm('Kick this student?')) return;

    const formData = new FormData();
    formData.append('session_id', userData.session_id);
    formData.append('roll_no', rollNo);

    await fetch(`${API_URL}/api/admin/student/kick`, {
      method: 'POST',
      body: formData
    });

    const res = await fetch(`${API_URL}/api/session/data?session_id=${userData.session_id}`);
    const data = await res.json();
    setSessionData(data);
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('session_id', userData.session_id);
    formData.append('file', file);

    await fetch(`${API_URL}/api/admin/upload`, {
      method: 'POST',
      body: formData
    });

    alert('File uploaded successfully');
    
    // Refresh
    const res = await fetch(`${API_URL}/api/session/data?session_id=${userData.session_id}`);
    const data = await res.json();
    setSessionData(data);
  };

  const addTask = async () => {
    if (!newTask.trim()) return;

    const formData = new FormData();
    formData.append('session_id', userData.session_id);
    formData.append('task', newTask);

    await fetch(`${API_URL}/api/admin/task/add`, {
      method: 'POST',
      body: formData
    });

    setNewTask('');
    
    // Refresh
    const res = await fetch(`${API_URL}/api/session/data?session_id=${userData.session_id}`);
    const data = await res.json();
    setSessionData(data);
  };

  const startScreenShare = async () => {
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({
        video: { frameRate: { ideal: 30, max: 30 }, width: { ideal: 1280 } },
        audio: false
      });

      const formData = new FormData();
      formData.append('session_id', userData.session_id);

      await fetch(`${API_URL}/api/admin/screen/start`, {
        method: 'POST',
        body: formData
      });

      alert('Screen sharing started. Select "Entire Screen" for best experience.');
    } catch (err) {
      alert('Screen sharing cancelled or failed');
    }
  };

  const endSession = async () => {
    if (!window.confirm('End session and export data?')) return;

    const formData = new FormData();
    formData.append('session_id', userData.session_id);

    const res = await fetch(`${API_URL}/api/admin/session/end`, {
      method: 'POST',
      body: formData
    });

    const data = await res.json();
    
    if (data.success) {
      alert('Session ended. Excel file ready for download.');
      window.location.reload();
    }
  };

  if (!sessionData) return <div className="p-8">Loading...</div>;

  const students = Object.values(sessionData.students || {});

  return (
    <div className="min-h-screen flex">
      {/* Sidebar */}
      <div className="w-64 bg-white border-r">
        <div className="p-4 border-b">
          <h1 className="text-xl font-bold text-gray-900">Teacher Dashboard</h1>
        </div>
        <nav className="p-2">
          {[
            { id: 'overview', label: 'Session Overview', icon: Users },
            { id: 'chat', label: 'Chat Monitor', icon: MessageSquare },
            { id: 'media', label: 'Media Uploads', icon: Upload },
            { id: 'tasks', label: 'Tasks Manager', icon: CheckSquare }
          ].map(item => (
            <button
              key={item.id}
              onClick={() => setActiveSection(item.id)}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg mb-1 transition-all ${
                activeSection === item.id
                  ? 'bg-blue-50 text-blue-600'
                  : 'text-gray-700 hover:bg-gray-50'
              }`}
            >
              <item.icon className="w-5 h-5" />
              {item.label}
            </button>
          ))}
        </nav>
        <div className="absolute bottom-0 w-64 p-4 border-t">
          <button
            onClick={endSession}
            className="w-full py-2 bg-red-600 text-white rounded-lg hover:bg-red-700"
          >
            End Session
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 p-6 overflow-y-auto">
        {activeSection === 'overview' && (
          <div>
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-2xl font-bold text-gray-900">Session Overview</h2>
              <button
                onClick={startScreenShare}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                <Video className="inline w-4 h-4 mr-2" />
                Start Screen Share
              </button>
            </div>

            <div className="grid gap-4">
              {students.map(student => (
                <div key={student.roll_no} className="bg-white rounded-2xl shadow-md p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="font-medium text-gray-900">{student.name}</h3>
                      <p className="text-sm text-gray-500">
                        Roll No: {student.roll_no} • IP: {student.ip}
                      </p>
                      <p className="text-xs text-gray-400">
                        Joined: {new Date(student.join_time).toLocaleString()}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => toggleStudentMessaging(student.roll_no)}
                        className={`px-3 py-1 rounded-lg text-sm ${
                          student.can_message
                            ? 'bg-green-100 text-green-700'
                            : 'bg-red-100 text-red-700'
                        }`}
                      >
                        {student.can_message ? 'Disable Chat' : 'Enable Chat'}
                      </button>
                      <button
                        onClick={() => kickStudent(student.roll_no)}
                        className="px-3 py-1 bg-red-600 text-white rounded-lg text-sm hover:bg-red-700"
                      >
                        Kick
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeSection === 'chat' && (
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-6">Chat Monitor</h2>
            
            <div className="bg-white rounded-2xl shadow-md p-4 mb-4 h-96 overflow-y-auto">
              {messages.map(msg => (
                <div
                  key={msg.id}
                  className={`mb-3 p-3 rounded-lg ${
                    msg.reports && msg.reports.length > 0 ? 'bg-yellow-50 border border-yellow-200' : 'bg-gray-50'
                  }`}
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="font-medium">{msg.name}</span>
                      <span className="ml-2 text-sm text-gray-500">({msg.roll_no})</span>
                    </div>
                    <span className="text-xs text-gray-400">
                      {new Date(msg.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="text-gray-700 mt-1">{msg.message}</p>
                  {msg.reports && msg.reports.length > 0 && (
                    <div className="mt-2 text-sm text-yellow-700">
                      <AlertCircle className="inline w-4 h-4 mr-1" />
                      Reported by: {msg.reports.join(', ')}
                    </div>
                  )}
                </div>
              ))}
            </div>

            <div className="flex gap-2">
              <input
                type="text"
                value={teacherMessage}
                onChange={(e) => setTeacherMessage(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && sendTeacherMessage()}
                placeholder="Send announcement to class..."
                className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              />
              <button
                onClick={sendTeacherMessage}
                className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                <Send className="w-5 h-5" />
              </button>
            </div>
          </div>
        )}

        {activeSection === 'media' && (
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-6">Media Uploads</h2>
            
            <div className="bg-white rounded-2xl shadow-md p-8 mb-6">
              <label className="block w-full border-2 border-dashed border-gray-300 rounded-lg p-12 text-center cursor-pointer hover:border-blue-500 transition-all">
                <Upload className="w-12 h-12 mx-auto text-gray-400 mb-4" />
                <p className="text-gray-600 mb-2">Click to upload or drag and drop</p>
                <p className="text-sm text-gray-400">Maximum file size: 50MB</p>
                <input type="file" className="hidden" onChange={handleFileUpload} />
              </label>
            </div>

            <div className="grid grid-cols-3 gap-4">
              {(sessionData.shared_media || []).map(file => (
                <div key={file.id} className="bg-white rounded-2xl shadow-md p-4">
                  <FileText className="w-8 h-8 text-blue-600 mb-2" />
                  <h3 className="font-medium text-gray-900 truncate">{file.filename}</h3>
                  <p className="text-xs text-gray-500">{new Date(file.uploaded_at).toLocaleString()}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeSection === 'tasks' && (
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-6">Tasks Manager</h2>
            
            <div className="bg-white rounded-2xl shadow-md p-4 mb-6">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={newTask}
                  onChange={(e) => setNewTask(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && addTask()}
                  placeholder="Add a new task..."
                  className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
                <button
                  onClick={addTask}
                  className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Add Task
                </button>
              </div>
            </div>

            <div className="space-y-3">
              {(sessionData.tasks || []).map(task => (
                <div key={task.id} className="bg-white rounded-2xl shadow-md p-4">
                  <p className="text-gray-900">{task.text}</p>
                  <p className="text-xs text-gray-500 mt-1">
                    Added: {new Date(task.created_at).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}