"""Create a named staff account for the local CampusBite prototype."""
import os
import sys
import sqlite3
from werkzeug.security import generate_password_hash

db_path = os.environ.get("DATABASE_PATH", os.path.join(os.path.dirname(__file__), "campusbite.db"))
if len(sys.argv) != 4 or sys.argv[3] not in ("staff", "manager"):
    print("Usage: python create_staff.py USERNAME PASSWORD staff|manager")
    raise SystemExit(2)
username, password, role = sys.argv[1], sys.argv[2], sys.argv[3]
if len(username) < 3 or len(password) < 12:
    print("Username must be at least 3 characters; password at least 12 characters.")
    raise SystemExit(2)
with sqlite3.connect(db_path) as con:
    con.execute("INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)",
                (username, generate_password_hash(password), role))
print(f"Created {role} account: {username}")
