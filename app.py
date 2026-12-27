from fastapi import FastAPI, HTTPException, Request, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel
from pathlib import Path
import sqlite3
import hashlib
import secrets
import hmac
import uuid

# Create FastAPI application
app = FastAPI(title="KnowledgeGate")

# Session configuration
app.add_middleware(
    SessionMiddleware,
    secret_key="change-this-development-key-before-deployment",
    same_site="lax",
    https_only=False
)

# Project folders
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "users.db"
UPLOAD_DIR = BASE_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

UPLOAD_DIR.mkdir(exist_ok=True)

# Static files
app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)


# Database connection
def get_db():
    return sqlite3.connect(DB_PATH)


# Create database tables
def create_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                original_name TEXT NOT NULL,
                stored_name TEXT NOT NULL,
                uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)


create_database()


# Password hashing
def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200000
    ).hex()


# Request models
class RegisterData(BaseModel):
    name: str
    email: str
    password: str


class LoginData(BaseModel):
    email: str
    password: str


# Home page
@app.get("/")
def home():
    return FileResponse(TEMPLATES_DIR / "index.html")


# Register
@app.post("/register")
def register(data: RegisterData, request: Request):
    name = data.name.strip()
    email = data.email.strip().lower()

    if not name or "@" not in email:
        raise HTTPException(
            status_code=400,
            detail="Please enter valid information"
        )

    if len(data.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters"
        )

    salt = secrets.token_hex(16)
    password_hash = hash_password(data.password, salt)

    try:
        with get_db() as db:
            cursor = db.execute(
                """
                INSERT INTO users
                (name, email, password_hash, salt)
                VALUES (?, ?, ?, ?)
                """,
                (name, email, password_hash, salt)
            )
            user_id = cursor.lastrowid

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=400,
            detail="This email is already registered"
        )

    request.session.clear()
    request.session["user_id"] = user_id
    request.session["user_name"] = name

    return {"message": "Account created successfully"}


# Login
@app.post("/login")
def login(data: LoginData, request: Request):
    email = data.email.strip().lower()

    with get_db() as db:
        user = db.execute(
            """
            SELECT id, name, password_hash, salt
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    user_id, name, saved_hash, salt = user
    entered_hash = hash_password(data.password, salt)

    if not hmac.compare_digest(entered_hash, saved_hash):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    request.session.clear()
    request.session["user_id"] = user_id
    request.session["user_name"] = name

    return {"message": "Login successful"}


# Logout
@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out successfully"}


# Dashboard
@app.get("/dashboard")
def dashboard(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse("/", status_code=303)

    return FileResponse(TEMPLATES_DIR / "dashboard.html")


# Upload document
@app.post("/upload")
async def upload_document(
    request: Request,
    file: UploadFile = File(...)
):
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please login first"
        )

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file selected"
        )

    extension = Path(file.filename).suffix.lower()

    allowed_extensions = [".pdf", ".docx", ".doc", ".txt"]

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="File type not allowed"
        )

    content = await file.read(10 * 1024 * 1024 + 1)

    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="File is too large (10 MB maximum)"
        )

    stored_name = str(uuid.uuid4()) + extension
    file_path = UPLOAD_DIR / stored_name
    file_path.write_bytes(content)

    with get_db() as db:
        db.execute(
            """
            INSERT INTO documents
            (user_id, original_name, stored_name)
            VALUES (?, ?, ?)
            """,
            (user_id, Path(file.filename).name, stored_name)
        )

    return {"message": "Upload successful"}


# Get user's documents
@app.get("/documents")
def get_documents(request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please login first"
        )

    with get_db() as db:
        documents = db.execute(
            """
            SELECT id, original_name, uploaded_at
            FROM documents
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,)
        ).fetchall()

    return [
        {
            "id": doc[0],
            "filename": doc[1],
            "uploaded_at": doc[2]
        }
        for doc in documents
    ]


# Search documents by filename
@app.get("/search")
def search_documents(q: str, request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please login first"
        )

    with get_db() as db:
        documents = db.execute(
            """
            SELECT id, original_name, uploaded_at
            FROM documents
            WHERE user_id = ?
            AND original_name LIKE ?
            ORDER BY id DESC
            """,
            (user_id, f"%{q}%")
        ).fetchall()

    return [
        {
            "id": doc[0],
            "filename": doc[1],
            "uploaded_at": doc[2]
        }
        for doc in documents
    ]