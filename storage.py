"""SQLite records shared by the camera station and read-only student portal."""
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sqlite3
from datetime import datetime

DATA = Path(os.environ.get("SMARTVISION_TEAM_DATA", Path(__file__).resolve().parent / "team_data"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS students(
 id INTEGER PRIMARY KEY AUTOINCREMENT, roll TEXT NOT NULL COLLATE NOCASE UNIQUE,
 name TEXT NOT NULL, course TEXT NOT NULL COLLATE NOCASE, password TEXT NOT NULL,
 consent_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS samples(
 student INTEGER REFERENCES students ON DELETE CASCADE, png BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS meetings(
 id INTEGER PRIMARY KEY, course TEXT COLLATE NOCASE NOT NULL, day TEXT NOT NULL, period TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0,
 UNIQUE(course,day,period));
CREATE TABLE IF NOT EXISTS roster(
 meeting INTEGER REFERENCES meetings, student INTEGER REFERENCES students ON DELETE CASCADE,
 seen_at TEXT, PRIMARY KEY(meeting,student));
"""

def connect():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "attendance.sqlite3", timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA secure_delete=ON")
    db.executescript(SCHEMA)
    return db

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + "." + digest.hex()

def verify(password, stored):
    return hmac.compare_digest(password_hash(password, stored.split(".")[0]), stored)

def register(db, roll, name, course, password, samples):
    with db:
        student = db.execute("INSERT INTO students(roll,name,course,password,consent_at) VALUES(?,?,?,?,?)",
                             (roll, name, course, password_hash(password), datetime.now().astimezone().isoformat() if samples else "")).lastrowid
        db.executemany("INSERT INTO samples VALUES(?,?)", ((student, sample) for sample in samples))
    return student

def open_meeting(db, course, day, period):
    with db:
        created = db.execute("INSERT OR IGNORE INTO meetings(course,day,period) VALUES(?,?,?)", (course,day,period))
        meeting = db.execute("SELECT id FROM meetings WHERE course=? AND day=? AND period=?", (course,day,period)).fetchone()[0]
        if created.rowcount:
            db.execute("INSERT INTO roster(meeting,student) SELECT ?,id FROM students WHERE course=?", (meeting,course))
            if not db.execute("SELECT 1 FROM roster WHERE meeting=?", (meeting,)).fetchone():
                raise ValueError("Enroll a student in this course first.")
    return meeting

def mark(db, meeting, student, when):
    with db:
        return db.execute("UPDATE roster SET seen_at=? WHERE meeting=? AND student=? AND seen_at IS NULL AND EXISTS (SELECT 1 FROM meetings WHERE id=roster.meeting AND closed=0)",
                          (when, meeting, student)).rowcount == 1

def history(db, student):
    return db.execute("""SELECT day,seen_at,closed,course,period FROM roster JOIN meetings ON meetings.id=roster.meeting
                         WHERE student=? ORDER BY day DESC""", (student,)).fetchall()

SCHEMA += """
CREATE TABLE IF NOT EXISTS staff(
 username TEXT COLLATE NOCASE PRIMARY KEY, name TEXT NOT NULL, password TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('admin','teacher')));
"""

# Invalidate the live model whenever enrollment samples change, including CLI edits.
SCHEMA += """
CREATE TABLE IF NOT EXISTS face_revision(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL);
INSERT OR IGNORE INTO face_revision VALUES(1,0);
"""
for operation in ("insert", "update", "delete"):
    SCHEMA += f"""CREATE TRIGGER IF NOT EXISTS samples_after_{operation}
        AFTER {operation} ON samples BEGIN
        UPDATE face_revision SET revision=revision+1 WHERE id=1;
        END;"""
