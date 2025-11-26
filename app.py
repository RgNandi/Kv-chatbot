import os
import sqlite3
from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = "change_this_secret_in_production"

STUDENT_DB = "students.db"
CHAT_DB = "chat_history.db"
QNA_DB = "qna.db"

# ----------------- DB Initialization -----------------

def init_student_db():
    if not os.path.exists(STUDENT_DB):
        conn = sqlite3.connect(STUDENT_DB)
        c = conn.cursor()
        c.execute('''
            CREATE TABLE students (
                id TEXT PRIMARY KEY,
                name TEXT,
                class TEXT,
                attendance INTEGER,
                password_hash TEXT
            )
        ''')
        conn.commit()
        conn.close()

def init_chat_db():
    if not os.path.exists(CHAT_DB):
        conn = sqlite3.connect(CHAT_DB)
        c = conn.cursor()
        c.execute('''
            CREATE TABLE chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                user_message TEXT,
                bot_reply TEXT,
                timestamp TEXT
            )
        ''')
        conn.commit()
        conn.close()

def init_qna_db():
    seed_items = [
        ("What are the school timings?", "Regular school hours are from 9:00 AM to 4:00 PM."),
        ("What is the school address?", "The school is located at P M SHRI Kendriya Vidyalaya No.1, P T Rajan Road, Narimedu, Madurai - 625002."),
        ("How can I apply for admission?", "You can fill out the admission form online or collect it from the office."),
        ("What documents are required for admission?", "Birth certificate, previous school records, ID proof, and photos are required."),
        ("Are entrance tests conducted?", "Yes, entrance tests are conducted for selected grades."),
        ("What is the admission fee?", "Please contact the office for the updated fee structure."),
        ("When does admission start?", "Admissions usually open in the month of April."),
        ("How can I pay fees?", "Fees can be paid online, by card, or at the school office."),
        ("What is the last date to pay fees?", "The due date is the 10th of every month."),
        ("Is scholarship available?", "Yes, eligible students can apply through the office."),
        ("Which board is the school affiliated to?", "The school is affiliated with CBSE."),
        ("Which languages are taught?", "We offer Tamil as first language and English as secondary language."),
        ("How are exams conducted?", "Exams are conducted term-wise plus regular assessments."),
        ("Is extra coaching available?", "Yes, extra coaching is available for selected subjects."),
        ("When are parent meetings held?", "PTMs are conducted regularly."),
        ("Does the school have a library?", "Yes, we have a large library."),
        ("What sports facilities are available?", "We provide facilities for indoor and outdoor sports."),
        ("Is lunch provided?", "Yes, lunch is provided."),
        ("Is there a computer lab?", "Yes, all students get lab access."),
        ("Is medical facility available?", "We have a health room and trained nurse."),
        ("What is the uniform?", "Students must wear the prescribed uniform."),
        ("What is the attendance requirement?", "Students must maintain at least 75% attendance."),
        ("Are mobile phones allowed?", "No, mobile phones are not allowed."),
        ("What extracurricular activities are offered?", "Dance, music, arts, clubs, science clubs, and sports."),
        ("Are competitions held?", "Yes, many competitions happen."),
        ("Is online learning available?", "Yes, using Google Classroom."),
        ("How are homework updates shared?", "Shared through student portal/app.")
    ]

    if not os.path.exists(QNA_DB):
        conn = sqlite3.connect(QNA_DB)
        c = conn.cursor()
        c.execute('''
            CREATE TABLE qna (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT UNIQUE,
                answer TEXT
            )
        ''')
        c.executemany("INSERT INTO qna (keyword,answer) VALUES (?,?)", seed_items)
        conn.commit()
        conn.close()

def init_admin_table():
    conn = sqlite3.connect(QNA_DB)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            username TEXT PRIMARY KEY,
            password_hash TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_student_db()
init_chat_db()
init_qna_db()
init_admin_table()

# ----------------- Helpers -----------------

def get_qna_map():
    conn = sqlite3.connect(QNA_DB)
    c = conn.cursor()
    c.execute("SELECT keyword, answer FROM qna")
    rows = c.fetchall()
    conn.close()
    return {k.lower():v for k,v in rows}

def save_chat(user_id, user_msg, bot_msg):
    conn = sqlite3.connect(CHAT_DB)
    c = conn.cursor()
    c.execute("INSERT INTO chat_history (user_id,user_message,bot_reply,timestamp) VALUES (?,?,?,?)",
              (user_id, user_msg, bot_msg, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def find_response(message):
    msg = (message or "").lower()
    qna = get_qna_map()
    keys = sorted(qna.keys(), key=lambda k: -len(k))
    for k in keys:
        if k in msg: 
            return qna[k]

    # attendance lookup
    parts = msg.split()
    if parts and parts[0] in ("attendance", "attend", "darasippu"):
        if len(parts) >= 2:
            sid = parts[1].upper()
            conn = sqlite3.connect(STUDENT_DB)
            c = conn.cursor()
            c.execute("SELECT name,class,attendance FROM students WHERE id=?", (sid,))
            row = c.fetchone()
            conn.close()
            if row:
                return f"{row[0]} ({row[1]}) — Attendance: {row[2]}%."
            return "Student ID not found."
        return "Send: attendance S001"

    # timetable lookup
    if "timetable" in msg or "time table" in msg or "class schedule" in msg:
        import re
        m = re.search(r'(\d{1,2}[A-Za-z]?)', msg)
        if m:
            cls = m.group(1).upper()
            sample = {
                "9A":"Mon: Maths | Tue: Science | Wed: English | Thu: Social | Fri: Computer",
                "8B":"Mon: English | Tue: Maths | Wed: Science | Thu: PE | Fri: Art"
            }
            return sample.get(cls,f"Timetable for {cls} not found.")
        return "Tell me your class code (e.g., timetable 9A)."

    return "I'm not sure about this. Please contact the school office."

# ----------------- Routes -----------------

@app.route('/')
def root():
    if session.get('role')=='admin': 
        return redirect(url_for('admin_dashboard'))
    if session.get('role')=='student': 
        return redirect(url_for('chat_page'))
    return redirect(url_for('login_page'))

# ----------------- Login -----------------

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json() or {}
    username = data.get('username','').strip()
    password = data.get('password','').strip()
    role = data.get('role','').strip()

    if role=='admin':
        conn = sqlite3.connect(QNA_DB)
        c = conn.cursor()
        c.execute("SELECT password_hash FROM admins WHERE username=?", (username,))
        row = c.fetchone()
        conn.close()
        if row and check_password_hash(row[0], password):
            session['role']='admin'
            session['username']=username
            return jsonify({"ok":True,"role":"admin"})
        return jsonify({"ok":False,"error":"Invalid admin credentials"})
    
    else:
        conn = sqlite3.connect(STUDENT_DB)
        c = conn.cursor()
        c.execute("SELECT password_hash,name FROM students WHERE id=?", (username.upper(),))
        row = c.fetchone()
        conn.close()
        if row and check_password_hash(row[0], password):
            session['role']='student'
            session['username']=username.upper()
            session['name']=row[1]
            return jsonify({"ok":True,"role":"student","name":row[1]})
        return jsonify({"ok":False,"error":"Invalid student ID or password"})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

# ----------------- Signup Pages -----------------

@app.route('/signup/student')
def signup_student_page():
    return render_template('signup_student.html')

@app.route('/signup/admin')
def signup_admin_page():
    return render_template('signup_admin.html')

@app.route('/api/signup/admin', methods=['POST'])
def api_signup_admin():
    data = request.get_json() or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if not username or not password:
        return jsonify({"ok":False,"error":"username & password required"})
    conn = sqlite3.connect(QNA_DB)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO admins VALUES (?,?)", (username, generate_password_hash(password)))
        conn.commit()
        conn.close()
        return jsonify({"ok":True})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"ok":False,"error":"username exists"})

# ---------------------------------------------------------
# ⭐⭐ NEW: STUDENT SELF SIGNUP (Fix for your create button) ⭐⭐
# ---------------------------------------------------------

@app.route('/api/student/signup', methods=['POST'])
def student_self_signup():
    data = request.get_json() or {}
    sid = (data.get('id') or '').strip().upper()
    name = (data.get('name') or '').strip()
    cls = (data.get('class') or '').strip()
    password = data.get('password') or ''

    if not sid or not name or not password:
        return jsonify({"ok":False,"error":"All fields required"})

    pwd_hash = generate_password_hash(password)

    conn = sqlite3.connect(STUDENT_DB)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO students VALUES (?,?,?,?,?)",
                  (sid,name,cls,0,pwd_hash))
        conn.commit()
        conn.close()
        return jsonify({"ok":True})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"ok":False,"error":"Student ID already exists"})

# ----------------- Student Chat -----------------

@app.route('/chatpage')
def chat_page():
    if session.get('role')!='student': 
        return redirect(url_for('login_page'))
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def api_chat():
    if session.get('role') not in ('student','admin'):
        return jsonify({"error":"not authenticated"}),401
    data = request.get_json() or {}
    msg = data.get('message','').strip()
    user_id = session.get('username','guest')
    bot_reply = find_response(msg)
    save_chat(user_id,msg,bot_reply)
    return jsonify({"reply":bot_reply})

@app.route('/api/my_chats')
def api_my_chats():
    if session.get('role')!='student': 
        return jsonify({"error":"not student"}),401
    uid = session.get('username')
    conn = sqlite3.connect(CHAT_DB)
    c = conn.cursor()
    c.execute("SELECT id,user_message,bot_reply,timestamp FROM chat_history WHERE user_id=? ORDER BY id DESC LIMIT 200",(uid,))
    rows = list(reversed(c.fetchall()))
    conn.close()
    return jsonify(rows)

# ----------------- Admin Dashboard -----------------

@app.route('/admin')
def admin_dashboard():
    if session.get('role')!='admin': 
        return redirect(url_for('login_page'))
    return render_template('admin.html')

@app.route('/api/admin/chats')
def admin_chats():
    if session.get('role')!='admin': 
        return jsonify({"error":"not admin"}),401
    conn = sqlite3.connect(CHAT_DB)
    c = conn.cursor()
    c.execute("SELECT id,user_id,user_message,bot_reply,timestamp FROM chat_history ORDER BY id DESC LIMIT 500")
    rows = c.fetchall()
    conn.close()
    return jsonify(rows)

@app.route('/api/admin/qna')
def admin_qna():
    if session.get('role')!='admin': 
        return jsonify({"error":"not admin"}),401
    conn = sqlite3.connect(QNA_DB)
    c = conn.cursor()
    c.execute("SELECT id,keyword,answer FROM qna ORDER BY id")
    rows = c.fetchall()
    conn.close()
    return jsonify(rows)

@app.route('/api/admin/qna/add', methods=['POST'])
def admin_qna_add():
    if session.get('role')!='admin': 
        return jsonify({"error":"not admin"}),401
    data = request.get_json() or {}
    kw = (data.get('keyword') or '').strip().lower()
    ans = (data.get('answer') or '').strip()
    if not kw or not ans: 
        return jsonify({"ok":False,"error":"keyword & answer required"})

    conn = sqlite3.connect(QNA_DB)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO qna (keyword,answer) VALUES (?,?)", (kw,ans))
        conn.commit()
        conn.close()
        return jsonify({"ok":True})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"ok":False,"error":"keyword exists"})

@app.route('/api/admin/qna/delete', methods=['POST'])
def admin_qna_delete():
    if session.get('role')!='admin': 
        return jsonify({"error":"not admin"}),401
    data = request.get_json() or {}
    qid = data.get('id')
    if qid is None: 
        return jsonify({"ok":False,"error":"id required"})

    conn = sqlite3.connect(QNA_DB)
    c = conn.cursor()
    c.execute("DELETE FROM qna WHERE id=?", (qid,))
    conn.commit()
    conn.close()
    return jsonify({"ok":True})

@app.route('/api/admin/student/add', methods=['POST'])
def admin_add_student():
    if session.get('role')!='admin': 
        return jsonify({"error":"not admin"}),401

    data = request.get_json() or {}
    sid = (data.get('id') or '').strip().upper()
    name = (data.get('name') or '').strip()
    cls = (data.get('class') or '').strip()
    attendance = int(data.get('attendance') or 0)
    pwd = data.get('password') or 'pass123'

    if not sid or not name:
        return jsonify({"ok":False,"error":"id and name required"})

    pwd_hash = generate_password_hash(pwd)

    conn = sqlite3.connect(STUDENT_DB)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO students VALUES (?,?,?,?,?)",
                  (sid,name,cls,attendance,pwd_hash))
        conn.commit()
        conn.close()
        return jsonify({"ok":True})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"ok":False,"error":"student id exists"})

# ----------------- Run -----------------

if __name__=="__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
