
import streamlit as st
from datetime import date, timedelta
import calendar
import re
import random
import io
import sqlite3
import hashlib
import secrets
import json
import base64
from datetime import datetime
from pathlib import Path

# Optional document readers
try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None

try:
    from docx import Document
except Exception:
    Document = None

try:
    from pptx import Presentation
except Exception:
    Presentation = None

try:
    from PIL import Image
except Exception:
    Image = None

try:
    import pytesseract
except Exception:
    pytesseract = None


# =========================================================
# CONFIG
# =========================================================
st.set_page_config(
    page_title="LearnIQ AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =========================================================
# AUTHENTICATION + PER-USER PERSISTENCE
# =========================================================
DB_FILE = "learniq_users.db"


def init_database():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS user_state (
        user_id INTEGER PRIMARY KEY,
        state_json TEXT NOT NULL,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )""")
    conn.commit(); conn.close()


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()
    return salt, digest


def create_account(username, email, password):
    username, email = username.strip(), email.strip().lower()
    if len(username) < 3: return False, "Username must have at least 3 characters."
    if "@" not in email or "." not in email: return False, "Enter a valid email address."
    if len(password) < 6: return False, "Password must have at least 6 characters."
    salt, digest = hash_password(password)
    conn = sqlite3.connect(DB_FILE)
    try:
        conn.execute("INSERT INTO users(username,email,password_hash,salt) VALUES(?,?,?,?)", (username,email,digest,salt))
        conn.commit(); return True, "Account created successfully."
    except sqlite3.IntegrityError: return False, "Username or email already exists."
    finally: conn.close()


def authenticate(login_value, password):
    conn = sqlite3.connect(DB_FILE)
    row = conn.execute("SELECT id,username,email,password_hash,salt FROM users WHERE username=? OR email=?", (login_value.strip(), login_value.strip().lower())).fetchone()
    conn.close()
    if not row: return None
    _, digest = hash_password(password, row[4])
    if secrets.compare_digest(digest, row[3]):
        return {"id": row[0], "username": row[1], "email": row[2]}
    return None


STATE_KEYS = [
    "materials","material_text","material_name","material_type","history","xp","activity_dates",
    "flashcards","flash_index","flash_known","flash_revision","study_plan","tutor_history",
    "tutor_context","tutor_context_label","tutor_context_parts","quiz_questions","quiz_answers",
    "quiz_submitted","quiz_difficulty","quiz_scope","quiz_count","summary_mode","strong_topics","weak_topics",
    "study_minutes","daily_goal","completed_days"
]


def save_user_state():
    user = st.session_state.get("user")
    if not user: return
    state = {k: st.session_state.get(k) for k in STATE_KEYS if k in st.session_state}
    try:
        payload = json.dumps(state, default=str)
        conn = sqlite3.connect(DB_FILE)
        conn.execute("INSERT INTO user_state(user_id,state_json,updated_at) VALUES(?,?,CURRENT_TIMESTAMP) ON CONFLICT(user_id) DO UPDATE SET state_json=excluded.state_json,updated_at=CURRENT_TIMESTAMP", (user["id"], payload))
        conn.commit(); conn.close()
    except Exception:
        pass


def load_user_state(user_id):
    conn = sqlite3.connect(DB_FILE)
    row = conn.execute("SELECT state_json FROM user_state WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    if not row: return
    try:
        state = json.loads(row[0])
        for k,v in state.items(): st.session_state[k] = v
    except Exception:
        pass


def do_logout():
    save_user_state()
    for k in list(st.session_state.keys()): del st.session_state[k]
    st.session_state.logged_in = False
    st.session_state.user = None
    st.rerun()


init_database()
if "logged_in" not in st.session_state: st.session_state.logged_in = False
if "user" not in st.session_state: st.session_state.user = None


def login_screen():
    st.markdown('<div class="main-title">🧠 LearnIQ AI</div>', unsafe_allow_html=True)
    st.markdown('<div class="subtitle">AI-Powered Personal Learning Companion</div>', unsafe_allow_html=True)
    st.markdown("---")
    _, center, _ = st.columns([1,2,1])
    with center:
        login_tab, signup_tab = st.tabs(["🔐 Login", "📝 Create Account"])
        with login_tab:
            st.markdown("### Welcome Back 👋")
            identity = st.text_input("Username or Email", key="login_identity")
            password = st.text_input("Password", type="password", key="login_password")
            if st.button("🚀 Login", use_container_width=True):
                user = authenticate(identity, password)
                if user:
                    st.session_state.logged_in = True; st.session_state.user = user
                    load_user_state(user["id"]); st.rerun()
                else: st.error("Invalid username/email or password.")
        with signup_tab:
            st.markdown("### Create Your Account")
            u = st.text_input("Username", key="signup_username")
            e = st.text_input("Email", key="signup_email")
            p1 = st.text_input("Password", type="password", key="signup_password")
            p2 = st.text_input("Confirm Password", type="password", key="signup_confirm")
            if st.button("✨ Create Account", use_container_width=True):
                if p1 != p2: st.error("Passwords do not match.")
                else:
                    ok,msg=create_account(u,e,p1)
                    (st.success if ok else st.error)(msg)
    st.stop()


if not st.session_state.logged_in:
    login_screen()

# =========================================================
# COLORFUL PROFESSIONAL UI
# =========================================================
st.markdown("""
<style>
.stApp {
    background:
        radial-gradient(circle at 8% 5%, rgba(124,58,237,.14), transparent 24%),
        radial-gradient(circle at 92% 8%, rgba(14,165,233,.14), transparent 24%),
        radial-gradient(circle at 55% 95%, rgba(16,185,129,.10), transparent 28%),
        linear-gradient(135deg,#faf8ff 0%,#f4f9ff 48%,#f8fffc 100%);
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#21145f 0%,#352078 48%,#12345e 100%);
}
[data-testid="stSidebar"] * { color:white !important; }

.side-stat{
    display:flex;
    align-items:center;
    gap:14px;
    background:rgba(255,255,255,.97);
    color:#1e1b4b !important;
    border-radius:20px;
    padding:18px 16px;
    margin:14px 0;
    min-height:95px;
    box-shadow:0 10px 25px rgba(0,0,0,.16);
}
.side-stat *{
    color:#1e1b4b !important;
}
.side-stat b{
    display:block;
    font-size:27px;
    line-height:1.1;
}
.side-stat span{
    display:block;
    color:#64748b !important;
    font-size:13px;
    margin-top:4px;
}
.side-icon{
    font-size:28px;
    width:48px;
    height:48px;
    display:flex;
    align-items:center;
    justify-content:center;
    border-radius:14px;
    background:linear-gradient(135deg,#ede9fe,#dbeafe);
}

.main-title {
    font-size:42px;
    font-weight:900;
    background:linear-gradient(90deg,#7c3aed,#0891b2,#059669);
    -webkit-background-clip:text;
    -webkit-text-fill-color:transparent;
    margin-bottom:0;
}
.subtitle {color:#64748b;font-size:17px;}

.section-title {
    font-size:27px;
    font-weight:850;
    color:#1e1b4b;
    margin:18px 0 12px;
}

.card {
    padding:20px;
    border-radius:20px;
    background:rgba(255,255,255,.94);
    border:1px solid rgba(148,163,184,.24);
    box-shadow:0 10px 30px rgba(30,41,59,.08);
    margin:10px 0;
}

.stat-card {
    padding:20px;
    border-radius:20px;
    color:white;
    min-height:125px;
    box-shadow:0 12px 28px rgba(0,0,0,.12);
}
.stat-purple{background:linear-gradient(135deg,#6d28d9,#a855f7);}
.stat-blue{background:linear-gradient(135deg,#0369a1,#06b6d4);}
.stat-green{background:linear-gradient(135deg,#047857,#10b981);}
.stat-orange{background:linear-gradient(135deg,#c2410c,#f59e0b);}

.content-box {
    padding:18px 20px;
    border-radius:18px;
    margin:12px 0;
    color:#172033;
}
.concept-box{background:linear-gradient(135deg,#f3e8ff,#ede9fe);border-left:7px solid #7c3aed;}
.definition-box{background:linear-gradient(135deg,#fef9c3,#fef3c7);border-left:7px solid #eab308;}
.example-box{background:linear-gradient(135deg,#dcfce7,#d1fae5);border-left:7px solid #10b981;}
.explanation-box{background:linear-gradient(135deg,#dbeafe,#cffafe);border-left:7px solid #0284c7;}
.exam-box{background:linear-gradient(135deg,#ffe4e6,#ffedd5);border-left:7px solid #f43f5e;}
.formula-box{background:linear-gradient(135deg,#ede9fe,#e0e7ff);border-left:7px solid #6366f1;}
.warning-box{background:linear-gradient(135deg,#fff7ed,#fef3c7);border-left:7px solid #f97316;}

.content-title{font-weight:850;font-size:18px;margin-bottom:7px;}

.quiz-easy{background:linear-gradient(135deg,#ecfdf5,#dcfce7);border-left:8px solid #16a34a;}
.quiz-medium{background:linear-gradient(135deg,#fefce8,#fef3c7);border-left:8px solid #ca8a04;}
.quiz-hard{background:linear-gradient(135deg,#fff1f2,#fee2e2);border-left:8px solid #dc2626;}

.mode-quick{background:linear-gradient(135deg,#e0f2fe,#dbeafe);border-left:8px solid #0284c7;}
.mode-detailed{background:linear-gradient(135deg,#f3e8ff,#ede9fe);border-left:8px solid #7c3aed;}
.mode-exam{background:linear-gradient(135deg,#ffe4e6,#ffedd5);border-left:8px solid #e11d48;}
.mode-beginner{background:linear-gradient(135deg,#dcfce7,#d1fae5);border-left:8px solid #059669;}
.mode-bullet{background:linear-gradient(135deg,#fef9c3,#fef3c7);border-left:8px solid #d97706;}

.flashcard{
    padding:35px;
    border-radius:25px;
    background:linear-gradient(135deg,#4338ca,#7c3aed,#0891b2);
    color:white;
    text-align:center;
    box-shadow:0 16px 35px rgba(79,70,229,.25);
}

.chat-user{
    padding:15px 18px;
    border-radius:18px 18px 5px 18px;
    background:linear-gradient(135deg,#ede9fe,#ddd6fe);
    border-left:6px solid #7c3aed;
    margin:8px 0 8px 10%;
}
.chat-ai{
    padding:15px 18px;
    border-radius:18px 18px 18px 5px;
    background:linear-gradient(135deg,#dbeafe,#cffafe);
    border-left:6px solid #0284c7;
    margin:8px 10% 8px 0;
}

.calendar-grid{display:grid;grid-template-columns:repeat(7,1fr);gap:7px;}
.cal-head{text-align:center;font-weight:800;color:#64748b;}
.cal-day{min-height:58px;border-radius:13px;padding:7px;border:1px solid #e2e8f0;background:#f8fafc;font-size:12px;}
.cal-active{background:#bbf7d0;border:2px solid #16a34a;color:#14532d;font-weight:800;}
.cal-today{background:#ede9fe;border:2px solid #8b5cf6;color:#4c1d95;font-weight:800;}
.cal-inactive{background:#dbeafe;border:2px solid #60a5fa;color:#1e3a8a;}
.cal-future{background:#f1f5f9;border:1px solid #cbd5e1;color:#94a3b8;}
.cal-empty{background:transparent;border:none;}

.badge-card{
    padding:18px;
    border-radius:18px;
    background:linear-gradient(135deg,#fef3c7,#fde68a);
    border:2px solid #f59e0b;
    margin:8px 0;
}

.stButton>button{
    border-radius:12px;
    border:none;
    font-weight:750;
    background:linear-gradient(90deg,#6366f1,#8b5cf6);
    color:white;
}
.stButton>button:hover{transform:translateY(-1px);box-shadow:0 7px 18px rgba(99,102,241,.25);}

div[data-testid="stMetric"]{
    background:white;padding:14px;border-radius:16px;
    box-shadow:0 5px 18px rgba(15,23,42,.07);
}

hr{
    border:none;height:3px;
    background:linear-gradient(90deg,#7c3aed,#06b6d4,#10b981);
    border-radius:5px;
}
</style>
""", unsafe_allow_html=True)


# =========================================================
# SESSION STATE
# =========================================================
defaults = {
    "materials": [],
    "material_text": "",
    "material_name": "",
    "material_type": "",
    "history": [],
    "xp": 0,
    "activity_dates": [],
    "flashcards": [],
    "flash_index": 0,
    "flash_known": 0,
    "flash_revision": 0,
    "study_plan": [],
    "tutor_history": [],
    "tutor_context": "",
    "tutor_context_label": "Whole Material",
    "tutor_context_parts": [],
    "quiz_questions": [],
    "quiz_answers": {},
    "quiz_submitted": False,
    "quiz_difficulty": "",
    "quiz_scope": "",
    "quiz_count": 0,
    "summary_mode": "Detailed",
    "strong_topics": [],
    "weak_topics": [],
    "study_minutes": 0,
    "daily_goal": 60,
    "completed_days": [],
}
for k,v in defaults.items():
    if k not in st.session_state:
        st.session_state[k]=v


# =========================================================
# BASIC HELPERS
# =========================================================
def clean_text(text):
    return re.sub(r"\s+"," ",text or "").strip()

def sentences(text):
    text=clean_text(text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+",text) if s.strip()]

def mark_activity():
    d=date.today().isoformat()
    if d not in st.session_state.activity_dates:
        st.session_state.activity_dates.append(d)

def add_xp(n):
    st.session_state.xp += n
    mark_activity()

def level():
    return st.session_state.xp//100+1

def transcribe_audio_bytes(audio_bytes, suffix=".wav"):
    """Transcribe recorded/uploaded audio with faster-whisper."""
    import tempfile, os

    temp_path = None
    try:
        from faster_whisper import WhisperModel

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
            f.write(audio_bytes)
            temp_path = f.name

        # tiny model keeps local CPU usage practical for a student project.
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, info = model.transcribe(
            temp_path,
            language="en",
            vad_filter=True
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()

        if not text:
            return ""
        return text
    finally:
        if temp_path:
            try:
                os.remove(temp_path)
            except Exception:
                pass


def extract_audio(uploaded):
    """Return an English transcript from an uploaded/recorded audio file."""
    try:
        transcript = transcribe_audio_bytes(
            uploaded.getvalue(),
            Path(uploaded.name).suffix or ".wav"
        )
        if transcript:
            return "[AUDIO TRANSCRIPT]\n" + transcript
        return "[AUDIO FILE]\nNo speech was detected."
    except ImportError:
        return (
            "[AUDIO FILE]\n"
            "Audio received successfully, but Whisper is not installed. "
            "Run: pip install faster-whisper"
        )
    except Exception as e:
        return (
            "[AUDIO FILE]\n"
            f"Audio received, but transcription failed: {e}"
        )


def extract_video(uploaded):
    try:
        import tempfile, os
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded.name).suffix) as f:
            f.write(uploaded.getvalue()); path=f.name
        try:
            from faster_whisper import WhisperModel
            model=WhisperModel("tiny", device="cpu", compute_type="int8")
            segments,_=model.transcribe(path)
            text=" ".join(seg.text.strip() for seg in segments)
            return "[VIDEO TRANSCRIPT]\n" + (text or "No speech was detected in the video.")
        finally:
            try: os.remove(path)
            except Exception: pass
    except Exception:
        return "[VIDEO FILE]\nVideo uploaded successfully. Automatic video transcription requires an optional Whisper-compatible package. The uploaded video can still be previewed in My Material."


def extract_file(uploaded):
    name=uploaded.name.lower()
    data=uploaded.read()

    if name.endswith(".txt"):
        return data.decode("utf-8",errors="ignore"), "text"

    if name.endswith(".pdf") and PdfReader:
        reader=PdfReader(io.BytesIO(data))
        out=[]
        for i,p in enumerate(reader.pages,1):
            out.append(f"[PAGE {i}]\n{p.extract_text() or ''}")
        return "\n\n".join(out), "pdf"

    if name.endswith(".docx") and Document:
        doc=Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip()), "docx"

    if name.endswith(".pptx") and Presentation:
        prs=Presentation(io.BytesIO(data))
        out=[]
        for i,slide in enumerate(prs.slides,1):
            parts=[]
            for shape in slide.shapes:
                if hasattr(shape,"text") and shape.text.strip():
                    parts.append(shape.text.strip())
            out.append(f"[SLIDE {i}]\n"+"\n".join(parts))
        return "\n\n".join(out), "pptx"

    if name.endswith((".png",".jpg",".jpeg",".webp")):
        if Image and pytesseract:
            img=Image.open(io.BytesIO(data))
            return pytesseract.image_to_string(img), "image"
        return "Image uploaded. OCR package is not installed, so text extraction is unavailable.", "image"

    if name.endswith((".mp3",".wav",".m4a",".mp4",".mov",".avi")):
        return "Media file uploaded. Audio/video transcription requires a speech-to-text model or API connection.", "media"

    return "", "unknown"

def block_extract(text, tag, n):
    pattern=rf"\[{tag}\s+{n}\](.*?)(?=\[(?:PAGE|SLIDE)\s+\d+\]|\Z)"
    m=re.search(pattern,text,flags=re.I|re.S)
    return clean_text(m.group(1)) if m else ""

def get_page_slide(text, number, kind):
    return block_extract(text,"SLIDE" if kind=="slide" else "PAGE",number)

def get_range(text,start,end,kind):
    tag="SLIDE" if kind=="slide" else "PAGE"
    parts=[]
    for n in range(start,end+1):
        x=block_extract(text,tag,n)
        if x: parts.append(x)
    return "\n".join(parts)

def defs(text):
    return [s for s in sentences(text)
            if any(x in s.lower() for x in [" is "," means ","refers to","defined as"])][:8]

def examples(text):
    return [s for s in sentences(text)
            if any(x in s.lower() for x in ["example","for instance","such as"])][:8]

def formulas(text):
    found=[]
    for p in [
        r"[ŷy]\s*=\s*[^.\n]+",
        r"\b[A-Za-z]\s*=\s*[A-Za-z0-9₀₁₂₃₄₅₆₇₈₉+\-*/().\s]+"
    ]:
        for x in re.findall(p,text):
            x=clean_text(x)
            if len(x)>3 and x not in found:
                found.append(x)
    return found[:8]

def important_points(text,n=8):
    # Remove page/slide markers so quiz and summaries never repeat raw document labels.
    text=re.sub(r"\[(?:PAGE|SLIDE)\s+\d+\]", " ", text, flags=re.I)
    ss=sentences(text)
    keys=["important","predict","model","used","input","output","example","formula",
          "regression","classification","training","testing","sensor","relationship"]
    scored=[]
    for i,s in enumerate(ss):
        score=sum(k in s.lower() for k in keys)
        scored.append((score,-i,s))
    scored.sort(reverse=True)
    return [x[2] for x in scored[:n]]

def topics(text):
    # Prefer visible headings in uploaded slide/page text
    result=[]
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith("["): continue
        if len(line)<90 and len(line.split())<=12:
            if line not in result:
                result.append(line)
    return result[:12]


# =========================================================
# SMART TUTOR CONTEXT
# =========================================================
def resolve_tutor_context(prompt, full_text):
    q=prompt.lower().strip()

    # Explicit page/slide always has highest priority.
    m=re.search(r"(?:page|slide)\s*(\d+)\s*(?:to|-)\s*(\d+)",q)
    if m:
        start_num,end_num=int(m.group(1)),int(m.group(2))
        kind="slide" if "slide" in q else "page"
        selected=get_range(full_text,start_num,end_num,kind)
        if selected:
            return selected, f"{kind.title()}s {start_num}–{end_num}"

    m=re.search(r"(?:page|slide)\s*(\d+)",q)
    if m:
        n=int(m.group(1))
        kind="slide" if "slide" in q else "page"
        selected=get_page_slide(full_text,n,kind)
        if selected:
            return selected,f"{kind.title()} {n}"

    # Follow-up requests keep the previous page/slide/topic context.
    followup_terms=[
        "more simple","simpler","simple","explain again","again",
        "more easy","easy explain","in simple words","i don't understand",
        "didn't understand","what does this mean","explain this",
        "this slide","this page","second concept","first concept",
        "third concept","key points","only key points","main points",
        "important points","simply only"
    ]
    if any(t in q for t in followup_terms) and st.session_state.tutor_context:
        return st.session_state.tutor_context, st.session_state.tutor_context_label

    return full_text, "Whole Material"


def tutor_answer(prompt, context):
    q=prompt.lower().strip()

    ss=sentences(context)

    # Follow-up concept references stay inside the current page/slide.
    if "first concept" in q and ss:
        context=" ".join(ss[:2])
        ss=sentences(context)
    elif "second concept" in q and len(ss)>=4:
        context=" ".join(ss[2:4])
        ss=sentences(context)
    elif "third concept" in q and len(ss)>=6:
        context=" ".join(ss[4:6])
        ss=sentences(context)

    # KEY-POINT MODE: never repeat the raw document.
    key_mode=(
        "key points" in q or
        "only key" in q or
        "main points" in q or
        "important points" in q or
        "simply only" in q
    )
    if key_mode:
        points=important_points(context,5)
        if not points:
            points=ss[:5]
        return (
            "🟢 **Key Points Only**\n\n" +
            "\n".join(f"• {clean_key_point(x)}" for x in points[:5])
        )

    if any(x in q for x in [
        "more simple","simpler","simple","easy explain",
        "in simple words","i don't understand","didn't understand",
        "explain again"
    ]):
        core=" ".join(ss[:5])
        return (
            "🟢 **Very Simple Explanation**\n\n"
            + simple_rewrite(core)
            + "\n\n💡 **Think of it like this:**\n"
            + simple_example(context)
        )

    if "formula" in q:
        fs=formulas(context)
        if fs:
            return "💜 **Formula**\n\n" + "\n".join(f"• {x}" for x in fs)
        return "There is no clearly detected formula in this section."

    if "example" in q:
        ex=examples(context)
        return "🟢 **Example**\n\n" + "\n".join(f"• {x}" for x in ex) if ex else \
               "This section does not contain a clearly labelled example."

    if "question" in q or "quiz" in q:
        qs=generate_quiz(context,"Medium",3)
        return "🧠 **Practice Questions**\n\n" + "\n\n".join(
            f"{i+1}. {x['question']}" for i,x in enumerate(qs)
        )

    if "summary" in q:
        return "⚡ **Summary**\n\n" + "\n".join(
            f"• {clean_key_point(x)}" for x in important_points(context,6)
        )

    # Default answer is deliberately short and uses only current context.
    short_points=[clean_key_point(x) for x in ss[:6]]
    return (
        "🔵 **Simple Explanation**\n\n"
        + "\n".join(f"• {x}" for x in short_points)
    )

def clean_key_point(text):
    x=clean_text(text)
    # Remove extracted page/slide labels and trailing page numbers.
    x=re.sub(r"\[(?:PAGE|SLIDE)\s*\d+\]\s*", "", x, flags=re.I)
    x=re.sub(r"\s+\d+\s*$","",x)
    x=re.sub(r"\s{2,}"," ",x)
    return x[:300].strip()

def simple_rewrite(text):
    # Rule-based simplification: short sentences and simple connectors.
    replacements={
        "machine learning":"ML",
        "artificial intelligence":"AI",
        "continuous numerical values":"number values",
        "historical and real-time":"past and current",
        "automated decisions":"automatic decisions",
        "relationship":"connection",
        "prediction":"guessing an output",
        "classification":"putting something into a group",
    }
    x=clean_text(text)
    for a,b in replacements.items():
        x=re.sub(a,b,x,flags=re.I)
    ss=sentences(x)
    return " ".join(ss[:4])

def simple_example(context):
    low=context.lower()
    if "sensor" in low:
        return "A sensor collects a value. ML looks at that value and helps decide what may happen next."
    if "regression" in low:
        return "If temperature increases and energy use also increases, regression can learn that pattern."
    if "classification" in low:
        return "If a machine is either healthy or faulty, classification puts it into one of those groups."
    return "Think of ML as learning a pattern from examples and using that pattern to make a new decision."


# =========================================================
# COLORFUL CONTENT
# =========================================================
def render_content(text, detailed=True):
    if not text:
        st.info("No content available.")
        return

    ss=sentences(text)
    d=defs(text)
    ex=examples(text)
    fm=formulas(text)
    imp=important_points(text,8)

    st.markdown(
        f'<div class="content-box concept-box"><div class="content-title">🟣 CONCEPT</div>'
        f'{" ".join(ss[:2])}</div>',unsafe_allow_html=True)

    if d:
        st.markdown(
            '<div class="content-box definition-box"><div class="content-title">🟡 DEFINITIONS</div>'+
            "".join(f"<p>• {x}</p>" for x in d)+
            "</div>",unsafe_allow_html=True)

    if detailed:
        st.markdown(
            '<div class="content-box explanation-box"><div class="content-title">🔵 SIMPLE EXPLANATION</div>'+
            "".join(f"<p>• {x}</p>" for x in imp[:6])+
            "</div>",unsafe_allow_html=True)

    if fm:
        st.markdown(
            '<div class="content-box formula-box"><div class="content-title">💜 FORMULAS</div>'+
            "".join(f"<p><b>{x}</b></p>" for x in fm)+
            "</div>",unsafe_allow_html=True)

    if ex:
        st.markdown(
            '<div class="content-box example-box"><div class="content-title">🟢 EXAMPLES</div>'+
            "".join(f"<p>• {x}</p>" for x in ex)+
            "</div>",unsafe_allow_html=True)

    st.markdown(
        '<div class="content-box exam-box"><div class="content-title">🔴 EXAM IMPORTANT</div>'+
        "".join(f"<p>• {x}</p>" for x in imp[:6])+
        "</div>",unsafe_allow_html=True)


# =========================================================
# REAL DIFFERENT SUMMARY MODES
# =========================================================
def summary_data(text,mode):
    ss=sentences(text)
    d=defs(text)
    ex=examples(text)
    fm=formulas(text)
    imp=important_points(text,10)

    if mode=="Quick Revision":
        return {
            "overview":" ".join(ss[:1]),
            "key":imp[:3],"defs":d[:2],"examples":ex[:1],"formulas":fm[:2],
            "exam":imp[:3]
        }

    if mode=="Detailed":
        return {
            "overview":" ".join(ss[:5]),
            "key":imp[:10],"defs":d[:8],"examples":ex[:8],"formulas":fm[:8],
            "exam":imp[:8]
        }

    if mode=="Exam Revision":
        return {
            "overview":" ".join(ss[:2]),
            "key":imp[:5],"defs":d[:8],"examples":ex[:3],"formulas":fm[:8],
            "exam":imp[:10]
        }

    if mode=="Beginner":
        return {
            "overview":simple_rewrite(" ".join(ss[:3])),
            "key":[simple_rewrite(x) for x in imp[:5]],
            "defs":d[:4],
            "examples":ex[:4],
            "formulas":fm[:4],
            "exam":imp[:4]
        }

    return {
        "overview":"",
        "key":imp[:12],"defs":[],"examples":[],"formulas":fm[:5],"exam":[]
    }

def render_summary(data,mode):
    cls={
        "Quick Revision":"mode-quick",
        "Detailed":"mode-detailed",
        "Exam Revision":"mode-exam",
        "Beginner":"mode-beginner",
        "Bullet":"mode-bullet"
    }[mode]

    st.markdown(
        f'<div class="content-box {cls}"><div class="content-title">'
        f'{"⚡" if mode=="Quick Revision" else "📚" if mode=="Detailed" else "📝" if mode=="Exam Revision" else "👶" if mode=="Beginner" else "🔹"} {mode.upper()}</div>'
        f'{data["overview"]}</div>',unsafe_allow_html=True)

    if data["key"]:
        st.markdown('<div class="content-box explanation-box"><div class="content-title">🔵 KEY CONCEPTS</div>'+
                    "".join(f"<p>• {x}</p>" for x in data["key"])+"</div>",unsafe_allow_html=True)
    if data["defs"]:
        st.markdown('<div class="content-box definition-box"><div class="content-title">🟡 DEFINITIONS</div>'+
                    "".join(f"<p>• {x}</p>" for x in data["defs"])+"</div>",unsafe_allow_html=True)
    if data["examples"]:
        st.markdown('<div class="content-box example-box"><div class="content-title">🟢 EXAMPLES</div>'+
                    "".join(f"<p>• {x}</p>" for x in data["examples"])+"</div>",unsafe_allow_html=True)
    if data["formulas"]:
        st.markdown('<div class="content-box formula-box"><div class="content-title">💜 FORMULAS</div>'+
                    "".join(f"<p><b>{x}</b></p>" for x in data["formulas"])+"</div>",unsafe_allow_html=True)
    if data["exam"]:
        st.markdown('<div class="content-box exam-box"><div class="content-title">🔴 EXAM POINTS</div>'+
                    "".join(f"<p>• {x}</p>" for x in data["exam"])+"</div>",unsafe_allow_html=True)

    if mode=="Quick Revision":
        st.markdown('<div class="content-box warning-box"><b>⚡ 30-SECOND REVISION</b><br>'
                    'Read the concept → definitions → formulas → exam points.</div>',
                    unsafe_allow_html=True)
    elif mode=="Exam Revision":
        st.markdown('<div class="content-box exam-box"><b>📝 EXAM CHECKLIST</b><br>'
                    'Remember the definitions, formulas, applications and differences.</div>',
                    unsafe_allow_html=True)
    elif mode=="Beginner":
        st.markdown('<div class="content-box example-box"><b>👶 BEGINNER TIP</b><br>'
                    'First understand the idea with the example. Then remember the technical definition.</div>',
                    unsafe_allow_html=True)


# =========================================================
# QUIZ GENERATORS
# =========================================================
def q(question,options,answer,why):
    return {"question":question,"options":options,"answer":answer,"explanation":why}

def generate_easy(text,count):
    ss=important_points(text,max(count,8))
    ss=[re.sub(r"\[(?:PAGE|SLIDE)\s+\d+\]", "", x, flags=re.I).strip() for x in ss]
    out=[]
    for s in ss:
        if len(out)>=count: break
        out.append(q(
            f"Which idea is directly described by this statement?\n\n{s}",
            ["The concept described in the statement","A network password","An unrelated storage device","A programming language"],
            "The concept described in the statement",
            "This is a direct recall question. The answer comes directly from the supplied learning material."
        ))
    return out[:count]

def generate_medium(text,count):
    ss=sentences(text)
    out=[]
    for s in ss:
        if len(out)>=count: break
        low=s.lower()
        if "predict" in low or "regression" in low:
            out.append(q(
                "A smart system has sensor input and wants to estimate a numerical output. "
                "Which approach matches this use case?",
                ["Regression","File compression","Password hashing","Image formatting"],
                "Regression",
                "Regression is used when the target is a continuous numerical value."
            ))
        elif "classification" in low:
            out.append(q(
                "A sensor system must decide whether a machine is healthy or faulty. "
                "What type of ML output is this?",
                ["A class or category","A continuous temperature value","A file name","A network address"],
                "A class or category",
                "Healthy and faulty are categories, so the task is classification."
            ))
        elif "training" in low and "testing" in low:
            out.append(q(
                "Why is a separate testing stage useful in a machine-learning workflow?",
                ["To check how the trained model performs on unseen data",
                 "To delete all training data",
                 "To remove the input features",
                 "To guarantee every prediction is correct"],
                "To check how the trained model performs on unseen data",
                "Testing measures performance on data that was not used to fit the model."
            ))
        else:
            out.append(q(
                f"Which practical interpretation best fits the statement below?\n\n{s}",
                ["Use the learned idea to make a useful prediction or decision",
                 "Ignore the information completely",
                 "Remove every input",
                 "Replace the model with a password"],
                "Use the learned idea to make a useful prediction or decision",
                "Medium questions test how the concept is applied rather than only recalling its wording."
            ))
    return out[:count]

def generate_hard(text,count):
    ss=sentences(text)
    out=[]
    for s in ss:
        if len(out)>=count: break
        low=s.lower()

        m=re.search(r"(?:y|ŷ)\s*=\s*(\d+)\s*\+\s*(\d+)x",s,re.I)
        if m:
            b0=int(m.group(1)); b1=int(m.group(2))
            x1=5;x2=10
            increase=b1*(x2-x1)
            out.append(q(
                f"A regression model is ŷ = {b0} + {b1}x. "
                f"If x increases from {x1} to {x2}, by how much does the predicted value increase?",
                [str(increase),str(b1),str(b0+increase),str(b0+b1)],
                str(increase),
                f"The intercept stays unchanged. The change is slope × change in x = {b1} × ({x2}-{x1}) = {increase}."
            ))
        elif "higher" in low and ("energy" in low or "temperature" in low):
            out.append(q(
                "A model learned that higher temperature is associated with higher cooling energy use. "
                "If temperature rises while other relevant conditions stay the same, what should the model's prediction generally do?",
                ["Increase","Become exactly zero","Stop using the temperature input","Always become negative"],
                "Increase",
                "The stated learned relationship is positive: higher temperature is associated with higher predicted cooling energy."
            ))
        elif "input" in low and "output" in low:
            out.append(q(
                "Which scenario preserves the same basic supervised regression structure?",
                ["Use a measurable sensor feature to predict a continuous numerical value",
                 "Use no input and predict nothing",
                 "Predict only a category without numerical output",
                 "Delete the target values before learning"],
                "Use a measurable sensor feature to predict a continuous numerical value",
                "The key structure is an input feature connected to a continuous numerical target."
            ))
        else:
            out.append(q(
                f"Which conclusion requires the most understanding of the following statement?\n\n{s}",
                ["Apply the stated relationship to a new situation",
                 "Repeat the sentence without understanding it",
                 "Ignore the relationship",
                 "Assume every input has exactly the same output"],
                "Apply the stated relationship to a new situation",
                "Hard questions require transferring the concept to a new situation instead of copying a sentence."
            ))

    while len(out)<count:
        out.append(q(
            "A model has learned a relationship from training data. Which action best tests whether that relationship generalizes?",
            ["Evaluate it on previously unseen test data",
             "Evaluate it only on the exact training examples",
             "Delete the learned parameters",
             "Use no input data"],
            "Evaluate it on previously unseen test data",
            "A test set provides unseen examples for evaluating generalization."
        ))
    return out[:count]

def generate_quiz(text,difficulty,count):
    if difficulty=="Easy": return generate_easy(text,count)
    if difficulty=="Medium": return generate_medium(text,count)
    return generate_hard(text,count)


# =========================================================
# STUDY PLAN HELPERS
# =========================================================
def study_topics_from_material(text):
    """
    Build useful, non-repeating study topics from the uploaded material.
    Prefer visible page/slide headings, then fall back to keyword topics.
    """
    result=[]

    # Page/slide based titles: take the first meaningful phrase after the marker.
    blocks=re.findall(
        r"\[(?:PAGE|SLIDE)\s+(\d+)\](.*?)(?=\[(?:PAGE|SLIDE)\s+\d+\]|\Z)",
        text or "", flags=re.I|re.S
    )
    for number,body in blocks:
        body=clean_text(body)
        if not body:
            continue

        # Remove course-code/title noise where possible.
        body=re.sub(r"^B\d+[A-Z0-9]*\s*[•·-]?\s*", "", body, flags=re.I)
        body=re.sub(r"^Artificial Intelligence of Things\s*[•·-]?\s*", "", body, flags=re.I)

        # Look for common heading keywords.
        heading_patterns=[
            r"\b(ROADMAP)\b",
            r"\b(CONCEPT)\b",
            r"\b(CLASSIFICATION)\b",
            r"\b(REGRESSION)\b",
            r"\b(TRAINING(?:\s+AND\s+TESTING)?)\b",
            r"\b(STRAIGHT[- ]LINE MODEL)\b",
            r"\b(LINEAR REGRESSION)\b",
            r"\b(MULTIPLE REGRESSION)\b",
            r"\b(BINARY CLASSIFICATION)\b",
            r"\b(MULTICLASS CLASSIFICATION)\b",
            r"\b(SUPERVISED LEARNING)\b",
            r"\b(UNSUPERVISED LEARNING)\b",
        ]
        title=None
        upper=body.upper()
        for pat in heading_patterns:
            m=re.search(pat,upper)
            if m:
                title=m.group(1).title()
                break

        if not title:
            first=body.split(".")[0]
            words=first.split()
            title=" ".join(words[:8]).strip()

        if title and title not in result and len(title)>2:
            result.append(title)

    # Add concept topics from keyword detection if there are not enough page titles.
    keyword_topics=[
        ("AIoT & ML Basics",["aiot","machine learning","ml basics"]),
        ("Types of Machine Learning",["supervised","unsupervised","reinforcement"]),
        ("Training & Testing",["training","testing","train","test"]),
        ("Features & Labels",["features","labels"]),
        ("Regression",["regression"]),
        ("Linear Regression",["linear regression","straight-line model"]),
        ("Classification",["classification"]),
        ("IoT Sensor Applications",["sensor","iot"]),
        ("Prediction",["prediction","predict"]),
    ]
    low=(text or "").lower()
    for title,keys in keyword_topics:
        if any(k in low for k in keys) and title not in result:
            result.append(title)

    if not result:
        result=["Current Material"]

    return result[:14]


# =========================================================
# SIDEBAR
# =========================================================
st.sidebar.markdown("## 🧠 LearnIQ AI")
st.sidebar.markdown("<div style=\"color:#dbeafe !important;font-size:14px;\">Personal Learning Companion</div>", unsafe_allow_html=True)

user=st.session_state.get("user")
if user:
    st.sidebar.success(f"👋 {user['username']}")
    st.sidebar.caption(user["email"])
    if st.sidebar.button("🚪 Logout", use_container_width=True):
        do_logout()
st.sidebar.markdown("---")

page=st.sidebar.radio("Navigation",[
    "🏠 Dashboard","📚 My Material","✨ AI Summary","🧠 Quiz Center",
    "🤖 AI Tutor","🃏 Flashcards","📊 Progress","📅 Study Plan","🏆 Achievements"
])

st.sidebar.markdown("---")
st.sidebar.markdown(
    f"""
    <div class="side-stat">
        <div class="side-icon">⭐</div>
        <div><b>{st.session_state.xp}</b><span>XP Earned</span></div>
    </div>
    <div class="side-stat">
        <div class="side-icon">🏅</div>
        <div><b>{level()}</b><span>Current Level</span></div>
    </div>
    <div class="side-stat">
        <div class="side-icon">🔥</div>
        <div><b>{len(st.session_state.activity_dates)}</b><span>Active Days</span></div>
    </div>
    """,
    unsafe_allow_html=True
)


# =========================================================
# DASHBOARD
# =========================================================
if page=="🏠 Dashboard":
    st.markdown(f'<div class="main-title">Welcome, {st.session_state.user["username"]} 🧠</div>',unsafe_allow_html=True)
    st.markdown('<div class="subtitle">Learn smarter • Practice better • Improve every day</div>',unsafe_allow_html=True)
    st.markdown("---")

    cols=st.columns(4)
    cards=[
        ("stat-purple","⭐",st.session_state.xp,"XP Earned"),
        ("stat-blue","🏅",level(),"Current Level"),
        ("stat-green","🔥",len(st.session_state.activity_dates),"Active Days"),
        ("stat-orange","📝",len(st.session_state.history),"Quizzes Taken")
    ]
    for c,(cl,icon,val,label) in zip(cols,cards):
        c.markdown(f'<div class="stat-card {cl}"><h2>{icon} {val}</h2><b>{label}</b></div>',unsafe_allow_html=True)

    st.markdown('<div class="section-title">📅 Learning Streak Calendar</div>',unsafe_allow_html=True)
    today=date.today()
    st.markdown(f"### {calendar.month_name[today.month]} {today.year}")

    headers=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
    hcols=st.columns(7)
    for i,h in enumerate(headers):
        hcols[i].markdown(f"<div class='cal-head'>{h}</div>",unsafe_allow_html=True)

    for week in calendar.monthcalendar(today.year,today.month):
        cols=st.columns(7)
        for i,n in enumerate(week):
            if n==0:
                cols[i].markdown("<div class='cal-day cal-empty'></div>",unsafe_allow_html=True)
                continue
            d=date(today.year,today.month,n)
            ds=d.isoformat()
            if ds in st.session_state.activity_dates:
                cls="cal-active"; status="✓ Active"
            elif d==today:
                cls="cal-today"; status="Today"
            elif d>today:
                cls="cal-future"; status="Future"
            else:
                cls="cal-inactive"; status="Not used"
            cols[i].markdown(
                f"<div class='cal-day {cls}'><b>{n}</b><br>{status}</div>",
                unsafe_allow_html=True
            )

    if st.session_state.material_name:
        st.markdown(
            f'<div class="content-box example-box"><b>📖 Continue Learning</b><br>'
            f'{st.session_state.material_name}<br>'
            f'Use AI Summary, Quiz Center, AI Tutor or Flashcards.</div>',
            unsafe_allow_html=True)
    else:
        st.info("📚 Upload your first material from My Material.")


# =========================================================
# MATERIAL
# =========================================================
elif page=="📚 My Material":
    st.markdown('<div class="main-title">📚 My Material</div>',unsafe_allow_html=True)
    st.write("Upload your study material or paste your notes.")

    uploaded=st.file_uploader(
        "Upload PDF, DOCX, PPTX, TXT, image, audio or video",
        type=["pdf","docx","pptx","txt","png","jpg","jpeg","webp","mp3","wav","m4a","mp4","mov","avi"]
    )

    if uploaded and st.button("📥 Process Material"):
        extracted,typ=extract_file(uploaded)
        st.session_state.material_name=uploaded.name
        st.session_state.material_type=typ
        st.session_state.material_text=extracted
        st.session_state.tutor_context=""
        st.session_state.tutor_context_label="Whole Material"
        st.session_state.tutor_history=[]
        st.session_state.flashcards=[]
        if uploaded.name not in st.session_state.materials:
            st.session_state.materials.append(uploaded.name)
        add_xp(10)
        st.success("Material added successfully! 🎉")

    pasted=st.text_area("Or paste your learning material",height=180)
    if st.button("💾 Use Pasted Text") and pasted.strip():
        st.session_state.material_name="Pasted Learning Material"
        st.session_state.material_type="text"
        st.session_state.material_text=pasted.strip()
        st.session_state.tutor_context=""
        st.session_state.tutor_context_label="Whole Material"
        st.session_state.tutor_history=[]
        st.session_state.flashcards=[]
        add_xp(5)
        st.success("Pasted material added! 🎉")

    if st.session_state.material_text:
        st.markdown("---")
        st.markdown(f"### 📖 {st.session_state.material_name}")
        render_content(st.session_state.material_text)

        if st.session_state.material_type == "audio":
            st.info("🎧 Audio material loaded. If a transcript was detected, it is available above.")
        elif st.session_state.material_type == "video":
            st.info("🎥 Video material loaded. If a transcript was detected, it is available above.")


# =========================================================
# SUMMARY
# =========================================================
elif page=="✨ AI Summary":
    st.markdown('<div class="main-title">✨ AI Summary</div>',unsafe_allow_html=True)

    if not st.session_state.material_text:
        st.warning("Upload material first.")
    else:
        mode=st.radio(
            "Choose Summary Mode",
            ["Quick Revision","Detailed","Exam Revision","Beginner","Bullet"],
            horizontal=True,
            index=["Quick Revision","Detailed","Exam Revision","Beginner","Bullet"].index(st.session_state.summary_mode)
        )
        st.session_state.summary_mode=mode

        descriptions={
            "Quick Revision":"⚡ Only the highest-priority information for fast revision.",
            "Detailed":"📚 Full explanation with concepts, definitions, examples and formulas.",
            "Exam Revision":"📝 Exam-focused definitions, formulas, applications and important points.",
            "Beginner":"👶 Very simple explanation using easy words and examples.",
            "Bullet":"🔹 Short bullet-only revision."
        }
        st.info(descriptions[mode])

        render_summary(summary_data(st.session_state.material_text,mode),mode)

        if st.button("⭐ Mark Summary as Studied"):
            add_xp(10)
            st.success("+10 XP 🎉")


# =========================================================
# QUIZ
# =========================================================
elif page=="🧠 Quiz Center":
    st.markdown('<div class="main-title">🧠 Quiz Center</div>',unsafe_allow_html=True)

    if not st.session_state.material_text:
        st.warning("Upload material first.")
    else:
        c1,c2,c3=st.columns(3)
        with c1:
            scope=st.selectbox("Quiz Scope",["Full Material","Specific Topic","Weak Topics","Revision Quiz"])
        with c2:
            difficulty=st.selectbox("Difficulty",["Easy","Medium","Hard"])
        with c3:
            count=st.selectbox("Questions",[5,10,15,20])

        if difficulty=="Easy":
            st.markdown('<div class="content-box quiz-easy"><b>🟢 EASY</b><br>Direct recall, definitions and basic understanding.</div>',unsafe_allow_html=True)
        elif difficulty=="Medium":
            st.markdown('<div class="content-box quiz-medium"><b>🟡 MEDIUM</b><br>Application, interpretation and moderate reasoning.</div>',unsafe_allow_html=True)
        else:
            st.markdown('<div class="content-box quiz-hard"><b>🔴 HARD</b><br>Analysis, scenarios, calculations and concept transfer.</div>',unsafe_allow_html=True)

        if st.button("🚀 Generate Quiz"):
            st.session_state.quiz_questions=generate_quiz(st.session_state.material_text,difficulty,count)
            st.session_state.quiz_answers={}
            st.session_state.quiz_submitted=False
            st.session_state.quiz_difficulty=difficulty
            st.session_state.quiz_scope=scope
            st.session_state.quiz_count=count
            st.rerun()

        questions=st.session_state.quiz_questions
        saved_diff=st.session_state.quiz_difficulty or difficulty

        if questions:
            cls={"Easy":"quiz-easy","Medium":"quiz-medium","Hard":"quiz-hard"}[saved_diff]
            st.markdown(
                f'<div class="content-box {cls}"><h3>'
                f'{"🟢" if saved_diff=="Easy" else "🟡" if saved_diff=="Medium" else "🔴"} '
                f'{saved_diff} Quiz</h3>'
                f'{len(questions)} questions • {st.session_state.quiz_scope}</div>',
                unsafe_allow_html=True)

            for i,item in enumerate(questions):
                st.markdown(
                    f'<div class="card"><b>Question {i+1}</b><br><br>{item["question"]}</div>',
                    unsafe_allow_html=True)
                ans=st.radio(
                    f"Answer {i+1}",
                    item["options"],
                    index=None,
                    key=f"quiz_answer_{i}_{saved_diff}_{st.session_state.quiz_count}"
                )
                if ans is not None:
                    st.session_state.quiz_answers[i]=ans

            if st.button("✅ Submit Quiz"):
                unanswered=[i+1 for i in range(len(questions))
                            if i not in st.session_state.quiz_answers]

                if unanswered:
                    st.warning(
                        "⚠️ Please answer all questions before submitting. "
                        + "Unanswered: "
                        + ", ".join(map(str, unanswered))
                    )
                else:
                    score=sum(
                        st.session_state.quiz_answers.get(i)==item["answer"]
                        for i,item in enumerate(questions)
                    )
                    accuracy=int(score/len(questions)*100)
                    earned=score*10
                    st.session_state.history.append({
                        "date":date.today().isoformat(),
                        "difficulty":saved_diff,
                        "score":score,
                        "total":len(questions),
                        "accuracy":accuracy,
                        "xp":earned
                    })
                    add_xp(earned)
                    st.session_state.quiz_submitted=True
                    st.success(f"🎉 {score}/{len(questions)} • {accuracy}% • +{earned} XP")

            if st.session_state.quiz_submitted:
                st.markdown("### 📖 Answer Explanations")
                for i,item in enumerate(questions):
                    ok=st.session_state.quiz_answers.get(i)==item["answer"]
                    cls="example-box" if ok else "exam-box"
                    st.markdown(
                        f'<div class="content-box {cls}"><b>'
                        f'{"🟢 Correct" if ok else "🔴 Review"} — Q{i+1}</b><br>'
                        f'Correct answer: <b>{item["answer"]}</b><br>{item["explanation"]}</div>',
                        unsafe_allow_html=True)


# =========================================================
# AI TUTOR
# =========================================================
elif page=="🤖 AI Tutor":
    st.markdown('<div class="main-title">🤖 AI Tutor</div>',unsafe_allow_html=True)
    st.write("Ask about the whole material, a page/slide, a formula, a concept, or ask for a simpler explanation.")

    if not st.session_state.material_text:
        st.warning("Upload material first.")
    else:
        if st.session_state.tutor_context_label!="Whole Material":
            st.markdown(
                f'<div class="content-box formula-box"><b>📌 Current Tutor Context:</b> '
                f'{st.session_state.tutor_context_label}<br>'
                f'Follow-up questions like "more simple" will use this context.</div>',
                unsafe_allow_html=True)

        st.markdown("### 🎤 Voice Tutor")
        st.caption("Record an English question. LearnIQ AI will transcribe it with Whisper and send it to the tutor.")

        if "tutor_prompt" not in st.session_state:
            st.session_state.tutor_prompt = ""
        if "voice_audio_hash" not in st.session_state:
            st.session_state.voice_audio_hash = ""

        voice_audio = None
        try:
            voice_audio = st.audio_input("Record your question")
        except Exception:
            st.caption("Voice recording requires a recent Streamlit version. You can still type your question below.")

        if voice_audio is not None:
            import hashlib
            audio_bytes = voice_audio.getvalue()
            current_hash = hashlib.sha256(audio_bytes).hexdigest()
            st.audio(voice_audio)

            if current_hash != st.session_state.voice_audio_hash:
                st.session_state.voice_audio_hash = current_hash

                with st.spinner("🎧 Converting your voice to text..."):
                    try:
                        transcript = transcribe_audio_bytes(
                            audio_bytes,
                            Path(getattr(voice_audio, "name", "question.wav")).suffix or ".wav"
                        )
                    except ImportError:
                        transcript = ""
                        st.error("Whisper is not installed. Run: pip install faster-whisper")
                    except Exception as e:
                        transcript = ""
                        st.error(f"Voice transcription failed: {e}")

                if transcript:
                    st.session_state.tutor_prompt = transcript
                    st.success("✅ Voice converted to text successfully.")
                    st.markdown(
                        f'<div class="content-box explanation-box"><b>🎤 Your question:</b><br>{transcript}</div>',
                        unsafe_allow_html=True
                    )

                    selected, label = resolve_tutor_context(
                        transcript, st.session_state.material_text
                    )
                    st.session_state.tutor_context = selected
                    st.session_state.tutor_context_label = label

                    answer = tutor_answer(transcript, selected)
                    st.session_state.tutor_history.append(("You", transcript))
                    st.session_state.tutor_history.append(("Tutor", answer))
                    add_xp(5)
                    st.rerun()

        prompt=st.text_input(
            "Ask your tutor",
            key="tutor_prompt",
            placeholder='Example: Explain slide 1 simply / more simple / explain the formula'
        )

        if st.button("💬 Ask Tutor") and prompt.strip():
            selected,label=resolve_tutor_context(prompt,st.session_state.material_text)

            # Save selected context BEFORE generating follow-up answers
            st.session_state.tutor_context=selected
            st.session_state.tutor_context_label=label

            answer=tutor_answer(prompt,selected)

            st.session_state.tutor_history.append(("You",prompt))
            st.session_state.tutor_history.append(("Tutor",answer))
            add_xp(5)
            st.rerun()

        for role,msg in st.session_state.tutor_history[-12:]:
            if role=="You":
                st.markdown(f'<div class="chat-user"><b>👤 You</b><br>{msg}</div>',unsafe_allow_html=True)
            else:
                html=msg.replace("\n","<br>")
                st.markdown(f'<div class="chat-ai"><b>🤖 AI Tutor</b><br>{html}</div>',unsafe_allow_html=True)


# =========================================================
# FLASHCARDS
# =========================================================
elif page=="🃏 Flashcards":
    st.markdown('<div class="main-title">🃏 Flashcards</div>',unsafe_allow_html=True)

    if not st.session_state.material_text:
        st.warning("Upload material first.")
    else:
        if not st.session_state.flashcards:
            cards=[]
            for x in defs(st.session_state.material_text):
                cards.append(("Definition",x))
            for x in important_points(st.session_state.material_text,8):
                cards.append(("Key Concept",x))
            for x in examples(st.session_state.material_text):
                cards.append(("Example",x))
            st.session_state.flashcards=cards

        cards=st.session_state.flashcards
        if cards:
            idx=st.session_state.flash_index%len(cards)
            front,back=cards[idx]
            st.markdown(f'<div class="flashcard"><h2>{front}</h2><h3>Think first, then reveal 👇</h3></div>',unsafe_allow_html=True)
            with st.expander("🔍 Reveal Answer"):
                st.markdown(f'<div class="content-box explanation-box"><b>{back}</b></div>',unsafe_allow_html=True)

            a,b,c=st.columns(3)
            with a:
                if st.button("🟢 I Know"):
                    st.session_state.flash_known+=1
                    st.session_state.flash_index+=1
                    add_xp(5); st.rerun()
            with b:
                if st.button("🟠 Need Revision"):
                    st.session_state.flash_revision+=1
                    st.session_state.flash_index+=1
                    mark_activity(); st.rerun()
            with c:
                if st.button("➡️ Next"):
                    st.session_state.flash_index+=1; st.rerun()

            st.write(f"Card {idx+1}/{len(cards)} • 🟢 {st.session_state.flash_known} known • 🟠 {st.session_state.flash_revision} revision")


# =========================================================
# PROGRESS
# =========================================================
elif page=="📊 Progress":
    st.markdown('<div class="main-title">📊 Progress Analytics</div>',unsafe_allow_html=True)
    history=st.session_state.history

    if not history:
        st.info("Complete a quiz to see your progress.")
    else:
        avg=int(sum(x["accuracy"] for x in history)/len(history))
        total_xp=sum(x["xp"] for x in history)
        a,b,c=st.columns(3)
        a.metric("📝 Quizzes",len(history))
        b.metric("🎯 Average Accuracy",f"{avg}%")
        c.metric("⭐ Quiz XP",total_xp)

        st.markdown("### 📈 Accuracy")
        for i,x in enumerate(history,1):
            st.write(f"Quiz {i} — {x['accuracy']}%")
            st.progress(x["accuracy"]/100)

        st.markdown("### ⭐ XP Per Quiz")
        maxxp=max(x["xp"] for x in history) or 1
        for i,x in enumerate(history,1):
            st.write(f"Quiz {i} — +{x['xp']} XP")
            st.progress(x["xp"]/maxxp)

        for x in history:
            cls="example-box" if x["accuracy"]>=70 else "exam-box"
            st.markdown(
                f'<div class="content-box {cls}"><b>{x["date"]}</b> • {x["difficulty"]}<br>'
                f'{x["score"]}/{x["total"]} • {x["accuracy"]}%</div>',
                unsafe_allow_html=True)


# =========================================================
# STUDY PLAN
# =========================================================
elif page=="📅 Study Plan":
    st.markdown('<div class="main-title">📅 Personalized Study Plan</div>',unsafe_allow_html=True)
    st.markdown(
        '<div class="subtitle">Your plan is created from the topics in your uploaded material — not repeated generic text.</div>',
        unsafe_allow_html=True
    )

    if not st.session_state.material_text:
        st.warning("📚 Upload your material first so LearnIQ AI can build a topic-based plan.")
    else:
        c1,c2=st.columns(2)
        with c1:
            exam=st.date_input(
                "🎓 Exam Date",
                date.today()+timedelta(days=14),
                min_value=date.today()
            )
        with c2:
            minutes=st.slider("⏱️ Daily Study Time",15,240,60,15)

        weak=st.text_input(
            "🔴 Weak Topics (optional)",
            placeholder="Example: Regression, Classification"
        )

        material_topics=study_topics_from_material(st.session_state.material_text)
        weak_topics=[x.strip() for x in weak.split(",") if x.strip()]

        st.markdown("### 📚 Topics detected from your material")
        topic_cols=st.columns(min(4,len(material_topics)))
        for i,t in enumerate(material_topics):
            topic_cols[i%len(topic_cols)].markdown(
                f'<div class="content-box concept-box"><b>📌 {t}</b></div>',
                unsafe_allow_html=True
            )

        if st.button("🗓️ Create Smart Study Plan"):
            total_days=max((exam-date.today()).days,1)
            plan_days=min(total_days,14)

            pool=[]
            # Weak topics get priority, but are not repeated every day.
            for t in weak_topics:
                if t not in pool:
                    pool.append(t)
            for t in material_topics:
                if t not in pool:
                    pool.append(t)

            activities=[
                ("📖 Learn","Read and understand the topic"),
                ("🧠 Practice","Solve concept/application questions"),
                ("🃏 Flashcards","Revise definitions and key points"),
                ("📝 Quiz","Take a quiz on this topic"),
                ("🔁 Revision","Review mistakes and weak areas"),
            ]

            st.session_state.study_plan=[]
            for i in range(plan_days):
                topic=pool[i % len(pool)]
                # Avoid repeating the exact same topic/activity combination.
                activity_name,activity_desc=activities[i % len(activities)]
                st.session_state.study_plan.append({
                    "day":i+1,
                    "topic":topic,
                    "time":minutes,
                    "activity":activity_name,
                    "description":activity_desc
                })

            add_xp(5)
            st.success("🎉 Smart study plan created from your material!")

        if st.session_state.study_plan:
            st.markdown("### 🗓️ Your Plan")

            for x in st.session_state.study_plan:
                st.markdown(
                    f"""
                    <div class="content-box explanation-box">
                        <h3>Day {x["day"]} — {x["topic"]}</h3>
                        <p><b>{x["activity"]}</b> • {x["description"]}</p>
                        <p>⏱️ {x["time"]} minutes</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )


# =========================================================
# ACHIEVEMENTS
# =========================================================
elif page=="🏆 Achievements":
    st.markdown('<div class="main-title">🏆 Achievements</div>',unsafe_allow_html=True)

    xp=st.session_state.xp
    quizzes=len(st.session_state.history)
    days=len(st.session_state.activity_dates)

    items=[
        ("🌱 First Step",days>=1,"Complete a learning activity."),
        ("📚 Material Master",len(st.session_state.materials)>=1,"Add learning material."),
        ("🧠 Quiz Starter",quizzes>=1,"Complete your first quiz."),
        ("🔥 3-Day Learner",days>=3,"Study on three different days."),
        ("⭐ 100 XP",xp>=100,"Earn 100 XP."),
        ("🏆 500 XP",xp>=500,"Earn 500 XP.")
    ]

    for name,ok,desc in items:
        if ok:
            st.markdown(f'<div class="badge-card"><h3>{name}</h3><p>✅ Unlocked — {desc}</p></div>',unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="card"><h3>🔒 {name}</h3><p>{desc}</p></div>',unsafe_allow_html=True)


save_user_state()

# =========================================================
# FOOTER
# =========================================================
st.markdown("---")
st.markdown("<center>🧠 <b>LearnIQ AI</b> • Learn smarter • Practice better • Progress every day 🚀</center>",unsafe_allow_html=True)
