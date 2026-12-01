import getpass
from app import db, app
from werkzeug.security import generate_password_hash
with app.app_context():
    name=input('Username: ').strip()
    role=input('Role (manager/staff): ').strip()
    password=getpass.getpass('Password (12+ characters): ')
    if len(name)<3 or role not in ('manager','staff') or len(password)<12: raise SystemExit('Invalid account details')
    con=db(); con.execute('INSERT INTO staff(username,password_hash,role) VALUES(?,?,?) ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash,role=excluded.role,active=1',(name,generate_password_hash(password),role)); con.commit()
    print('Account saved. Sign in using your chosen credentials.')
