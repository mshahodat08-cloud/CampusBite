import os
import json
from datetime import date
from pathlib import Path
import sqlite3
import secrets
import re
import time
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, g, render_template, request, jsonify, session, redirect, url_for, abort, flash, Response
from werkzeug.security import generate_password_hash, check_password_hash
from operations_features import init_operations_db, register_operations, stock_check_and_reserve, restock_cancelled_order, analytics_numbers, order_timer_rows
from student_features import init_student_features_db, register_student_features, verify_signed_pickup, maybe_create_reminders, estimate_wait

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "campusbite.db"))
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or ("DEV-ONLY-" + secrets.token_urlsafe(24)),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
    MAX_CONTENT_LENGTH=64 * 1024,
    SESSION_REFRESH_EACH_REQUEST=False,
)

# Prototype data only. Replace with manager-approved menu/prices before any real trial.
MENU = [
    {"id":1,"name":"Uzbek Plov","category":"Main courses","price":28000,"description":"Traditional rice with beef, carrots and chickpeas.","time":12,"kcal":620,"tags":["Halal"],"allergens":["May contain celery"],"diet":["Halal"],"image":"https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=800&q=85","available":True},
    {"id":2,"name":"Grilled Chicken & Rice","category":"Main courses","price":32000,"description":"Grilled chicken, steamed rice and seasonal greens.","time":10,"kcal":540,"tags":["Halal","High protein"],"allergens":[],"diet":["Halal","High protein"],"image":"https://images.unsplash.com/photo-1532550907401-a500c9a57435?auto=format&fit=crop&w=800&q=85","available":True},
    {"id":3,"name":"Garden Fresh Salad","category":"Fresh & Healthy","price":19000,"description":"Seasonal vegetables with a light house dressing.","time":5,"kcal":280,"tags":["Vegetarian"],"allergens":["May contain sesame"],"diet":["Vegetarian","Vegan"],"image":"https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=800&q=85","available":True},
    {"id":4,"name":"Chicken Wrap","category":"Fast bites","price":24000,"description":"Warm tortilla, grilled chicken, crunchy salad and sauce.","time":7,"kcal":430,"tags":["Halal"],"allergens":["Wheat","Milk"],"diet":["Halal"],"image":"https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?auto=format&fit=crop&w=800&q=85","available":True},
    {"id":5,"name":"Lentil Soup","category":"Soups","price":16000,"description":"Comforting lentil soup with herbs and fresh bread.","time":5,"kcal":310,"tags":["Vegetarian"],"allergens":["Wheat"],"diet":["Vegetarian","Vegan"],"image":"https://images.unsplash.com/photo-1547592180-85f173990554?auto=format&fit=crop&w=800&q=85","available":True},
    {"id":6,"name":"Beef Burger","category":"Fast bites","price":35000,"description":"Beef patty, lettuce and tomato in a soft bun.","time":10,"kcal":680,"tags":["Popular"],"allergens":["Wheat","Milk","Egg"],"diet":[],"image":"https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=800&q=85","available":True},
    {"id":7,"name":"Seasonal Fruit Bowl","category":"Fresh & Healthy","price":15000,"description":"A colourful mix of fresh seasonal fruits.","time":3,"kcal":190,"tags":["Vegan"],"allergens":[],"diet":["Vegetarian","Vegan"],"image":"https://images.unsplash.com/photo-1490474418585-ba9bad8fd0ea?auto=format&fit=crop&w=800&q=85","available":True},
    {"id":8,"name":"Fresh Lemonade","category":"Drinks","price":9000,"description":"Fresh lemon and mint, served chilled.","time":2,"kcal":90,"tags":["Vegan"],"allergens":[],"diet":["Vegetarian","Vegan"],"image":"https://images.unsplash.com/photo-1513558161293-casdf3ed7f4?auto=format&fit=crop&w=800&q=85","available":True},
    {'id': 9, 'name': 'Still water 500 ml', 'category': 'Water', 'price': 4000, 'kcal': 0, 'description': 'Water', 'time': 1, 'tags': ['Vegetarian'], 'allergens': [], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1523362628745-0c100150b504?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Water', 'protein': 0},
    {'id': 10, 'name': 'Sparkling water', 'category': 'Water', 'price': 5000, 'kcal': 0, 'description': 'Carbonated water', 'time': 1, 'tags': ['Vegetarian'], 'allergens': [], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1523362628745-0c100150b504?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Carbonated water', 'protein': 0},
    {'id': 11, 'name': 'Wholegrain roll', 'category': 'Bakery', 'price': 5000, 'kcal': 180, 'description': 'Whole wheat flour, yeast, water', 'time': 1, 'tags': ['Vegetarian'], 'allergens': ['Wheat'], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Whole wheat flour, yeast, water', 'protein': 7},
    {'id': 12, 'name': 'Butter croissant', 'category': 'Bakery', 'price': 9000, 'kcal': 290, 'description': 'Wheat flour, butter, egg', 'time': 1, 'tags': ['Vegetarian'], 'allergens': ['Wheat', 'Milk', 'Egg'], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Wheat flour, butter, egg', 'protein': 6},
    {'id': 13, 'name': 'Oat and date bar', 'category': 'Snacks', 'price': 8000, 'kcal': 210, 'description': 'Oats, dates, seeds', 'time': 1, 'tags': ['Vegetarian'], 'allergens': ['May contain nuts', 'Sesame'], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1558961363-fa8fdf82db35?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Oats, dates, seeds', 'protein': 5},
    {'id': 14, 'name': 'Greek yoghurt & berries', 'category': 'Fresh & Healthy', 'price': 14000, 'kcal': 170, 'description': 'Milk yoghurt, berries', 'time': 1, 'tags': ['Vegetarian'], 'allergens': ['Milk'], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1488477181946-6428a0291777?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Milk yoghurt, berries', 'protein': 12},
    {'id': 15, 'name': 'Vegetable pasta', 'category': 'Main courses', 'price': 26000, 'kcal': 490, 'description': 'Pasta, tomatoes, vegetables', 'time': 9, 'tags': ['Vegetarian'], 'allergens': ['Wheat'], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1473093295043-cdd812d0e601?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Pasta, tomatoes, vegetables', 'protein': 15},
    {'id': 16, 'name': 'Mixed nuts', 'category': 'Snacks', 'price': 12000, 'kcal': 230, 'description': 'Almonds, cashews, walnuts', 'time': 1, 'tags': ['Vegetarian'], 'allergens': ['Tree nuts'], 'diet': ['Vegetarian'], 'image': 'https://images.unsplash.com/photo-1508061253366-f7da158b6d46?auto=format&fit=crop&w=800&q=85', 'available': True, 'ingredients': 'Almonds, cashews, walnuts', 'protein': 7},
]
for item, protein in zip(MENU, [24,38,6,27,16,31,2,0]):
    item["protein"]=protein
    item["ingredients"]=item["description"]
for item in MENU:
    if item['id'] in (1,5): item['category']='National dishes'
    if item['category']=='Fast bites': item['category']='Fast food'
for name,cat,price,desc in [('Lagman','National dishes',27000,'Noodles, beef and vegetables'),('Manti','National dishes',25000,'Steamed beef dumplings'),('Bifshteks','Main courses',30000,'Beef steak and potatoes'),('Chicken & Mushrooms','Main courses',32000,'Chicken, mushrooms and cream'),('Ramyon','Fast food',18000,'Noodles and broth'),('Snickers','Snacks',10000,'Packaged chocolate bar; check label'),('Lay’s','Snacks',12000,'Packaged potato chips; check label'),('Samsa','Bakery',9000,'Baked pastry with meat'),('Green tea','Drinks',5000,'Brewed green tea')]:
    MENU.append(dict(id=len(MENU)+1,name=name,category=cat,price=price,description=desc,ingredients=desc,time=10,kcal=None,protein=None,tags=[],allergens=['Check with staff'],diet=[],image='',available=True))
for name,price,photo in [('Espresso',9000,'1510707577719-ae7c14805e3a'),('Americano',12000,'1509042239860-f550ce710b93'),('Cappuccino',18000,'1534778101976-62847782c213'),('Latte',19000,'1541167760496-1628856ab772'),('Iced latte',22000,'1461023058943-07fcbe16d735'),('Mocha',23000,'1570968915860-54d5c301fa9f')]:
    MENU.append(dict(id=len(MENU)+1,name=name,category='Coffee',price=price,description='Freshly brewed coffee',ingredients='Coffee; ask staff about milk and syrups',time=4,kcal=None,protein=None,tags=[],allergens=['Check with staff'],diet=[],image='https://images.unsplash.com/photo-'+photo+'?w=600&fit=crop',available=True))
# AUT demo menu photography: all images are locally bundled, never remote hotlinks.
PHOTO_BY_NAME = {
    'Uzbek Plov':'plov.webp','Bifshteks':'bifshteks.webp',
    'Still water 500 ml':'water.webp','Sparkling water':'water.webp',
    'Cappuccino':'cappuccino.webp','Latte':'cappuccino.webp','Iced latte':'cappuccino.webp',
    'Butter croissant':'croissant.webp','Chicken Wrap':'wrap.webp',
}
for food in MENU:
    if food['name'] in PHOTO_BY_NAME:
        food['image']='/static/images/'+PHOTO_BY_NAME[food['name']]
    elif food['category']=='Coffee': food['image']='/static/images/cappuccino.webp'
    elif food['category'] in ('Water','Drinks'): food['image']='/static/images/water.webp'
    elif food['category']=='Bakery': food['image']='/static/images/croissant.webp'
    elif food['category']=='Main courses': food['image']='/static/images/bifshteks.webp'
    elif food['category']=='National dishes': food['image']='/static/images/plov.webp'
    elif food['category']=='Fast food': food['image']='/static/images/wrap.webp'
    elif food['category']=='Fresh & Healthy': food['image']='/static/images/potatoes.webp'
    else: food['image']='/static/images/brownie.webp'
AUT_EXTRAS = [
 ('Roasted Potatoes','Sides',9000,'Golden roasted potato wedges with herbs.','potatoes.webp',8),
 ('Chocolate Brownie','Snacks & Chocolate',14000,'Rich chocolate brownie with walnut pieces.','brownie.webp',5),
 ('Tiramisu Dessert','Desserts',22000,'Coffee cream, cocoa and soft cake layers.','tiramisu.webp',5),
 ('Chicken Wrap Deluxe','Main courses',24000,'Toasted chicken wrap with garden greens.','wrap.webp',7),
 ('Classic Croissant','Bakery',12000,'Flaky butter croissant baked golden.','croissant.webp',3),
 ('Grilled Steak & Garnish','Main courses',32000,'Juicy beef bifshteks with creamy potato garnish.','bifshteks.webp',14),
 ('Bottled Water (0.5 L)','Water',3000,'Pure drinking water.','water.webp',1),
 ('Cappuccino Classic','Coffee',15000,'Fresh espresso with steamed milk.','cappuccino.webp',5),
]
for name,cat,price,desc,img,minutes in AUT_EXTRAS:
    MENU.append(dict(id=len(MENU)+1,name=name,category=cat,price=price,description=desc,
      ingredients=desc,time=minutes,kcal=None,protein=None,tags=[],allergens=['Check with staff'],
      diet=[],image='/static/images/'+img,available=True))

SLOT_CAPACITY = int(os.environ.get("SLOT_CAPACITY", "8"))
SLOT_TIMES = ["12:00–12:10","12:10–12:20","12:20–12:30","12:30–12:40","12:40–12:50","12:50–13:00","13:00–13:10","13:10–13:20"]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH, timeout=10)
        g.db.execute("PRAGMA busy_timeout=10000")
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()

def init_db():
    # Fail closed on a deployed host: multiple WSGI workers require a stable secret.
    if os.environ.get('RENDER') and not os.environ.get('SECRET_KEY'):
        raise RuntimeError('Set a strong SECRET_KEY in Render environment variables.')
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=10) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA busy_timeout=10000")
        con.execute("""CREATE TABLE IF NOT EXISTS staff (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('manager','staff')),
            active INTEGER NOT NULL DEFAULT 1)""")
        con.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_code TEXT UNIQUE NOT NULL,
            lookup_hash TEXT NOT NULL, customer_name TEXT NOT NULL, student_ref TEXT,
            language TEXT NOT NULL DEFAULT 'en', pickup_slot TEXT NOT NULL,
            items_json TEXT NOT NULL, total INTEGER NOT NULL, status TEXT NOT NULL,
            payment_mode TEXT NOT NULL, created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS menu_state (
            item_id INTEGER PRIMARY KEY, available INTEGER NOT NULL, price INTEGER NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT, staff_username TEXT NOT NULL,
            action TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS rate_limits (
            key TEXT NOT NULL, ts REAL NOT NULL)""")
        con.commit()
        # Provision demo roles only when distinct credentials are explicitly configured.
        # Passwords are hashed; existing accounts are NOT overwritten on restart.
        bootstrap_accounts = [
            ("manager", os.environ.get("STAFF_USERNAME"), os.environ.get("STAFF_PASSWORD")),
            ("staff", os.environ.get("KITCHEN_STAFF_USERNAME"), os.environ.get("KITCHEN_STAFF_PASSWORD")),
        ]
        used_names = [name.strip() for _, name, password in bootstrap_accounts
                      if name and password and len(password) >= 12]
        if len(used_names) != len(set(used_names)):
            raise RuntimeError("Manager and kitchen Staff usernames must be different.")
        for role, name, password in bootstrap_accounts:
            if not name or not password:
                continue
            name = name.strip()
            if len(password) < 12 or not 3 <= len(name) <= 80:
                raise RuntimeError(f"Invalid {role} bootstrap credentials: username length 3-80 and password length 12+ required.")
            row = con.execute("SELECT role FROM staff WHERE username=?", (name,)).fetchone()
            if row and row[0] != role:
                raise RuntimeError("An existing user has this username with a different role.")
            if not row:
                con.execute("INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)",
                            (name, generate_password_hash(password), role))
        con.commit()
        con.execute("CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS categories (name TEXT PRIMARY KEY)")
        con.execute("CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY, rating INTEGER, message TEXT, created_at TEXT)")
        # Additive support-ticket migration, preserving existing feedback entries.
        feedback_cols={r[1] for r in con.execute('PRAGMA table_info(feedback)')}
        for column,definition in {'student_id':'INTEGER','kind':"TEXT NOT NULL DEFAULT 'experience'",'reply':'TEXT','replied_at':'TEXT'}.items():
            if column not in feedback_cols:
                con.execute(f'ALTER TABLE feedback ADD COLUMN {column} {definition}')
        con.execute('CREATE INDEX IF NOT EXISTS idx_feedback_student ON feedback(student_id,id)')
        con.execute("CREATE TABLE IF NOT EXISTS events (order_id INTEGER, status TEXT, at TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL)")
        # Additive migration: the existing student logins and orders remain intact.
        student_cols = {r[1] for r in con.execute('PRAGMA table_info(students)')}
        student_fields = {
            'display_name': 'TEXT', 'bio': 'TEXT',
            'preferred_language': "TEXT NOT NULL DEFAULT 'en'",
            'notification_opt_in': 'INTEGER NOT NULL DEFAULT 1',
            'avatar_theme': "TEXT NOT NULL DEFAULT 'sage'",
            'university_id':'TEXT', 'first_name':'TEXT', 'last_name':'TEXT',
            'faculty':'TEXT', 'section':'TEXT', 'phone':'TEXT', 'email':'TEXT', 'study_year':'INTEGER',
        }
        for column, definition in student_fields.items():
            if column not in student_cols:
                con.execute(f'ALTER TABLE students ADD COLUMN {column} {definition}')

        con.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_students_university_id ON students(university_id) WHERE university_id IS NOT NULL')
        con.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_students_email ON students(lower(email)) WHERE email IS NOT NULL')
        con.execute("""CREATE TABLE IF NOT EXISTS student_notifications(
            id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL,
            kind TEXT NOT NULL, title TEXT NOT NULL, message TEXT NOT NULL,
            created_at TEXT NOT NULL, read_at TEXT)""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_student_notices ON student_notifications(student_id,id)")
        con.execute("CREATE TABLE IF NOT EXISTS favourites(student_id INTEGER, item_id INTEGER, PRIMARY KEY(student_id,item_id))")
        con.execute("CREATE TABLE IF NOT EXISTS reviews(student_id INTEGER,item_id INTEGER,rating INTEGER,message TEXT, PRIMARY KEY(student_id,item_id))")
        cols={r[1] for r in con.execute('PRAGMA table_info(orders)')}
        if 'student_id' not in cols: con.execute('ALTER TABLE orders ADD COLUMN student_id INTEGER')
        if 'payment_state' not in cols: con.execute("ALTER TABLE orders ADD COLUMN payment_state TEXT NOT NULL DEFAULT 'unverified'")
        for item in MENU:
            con.execute("INSERT OR IGNORE INTO products VALUES (?,?)",(item['id'],json.dumps(item)))
            con.execute("INSERT OR IGNORE INTO categories VALUES (?)",(item['category'],))
            con.execute("INSERT OR IGNORE INTO menu_state(item_id,available,price) VALUES(?,?,?)",
                        (item["id"], int(item["available"]), item["price"]))
        con.execute("CREATE INDEX IF NOT EXISTS idx_orders_slot_status ON orders(pickup_slot,status)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_orders_student ON orders(student_id)")
        init_operations_db(con)
        init_student_features_db(con)
        con.execute("CREATE INDEX IF NOT EXISTS idx_events_order ON events(order_id,at)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_rate_key_ts ON rate_limits(key,ts)")
        con.commit()

@app.before_request
def security_and_csrf():
    # Per-session CSRF token. All state-changing browser requests must include it.
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
        if not token or not secrets.compare_digest(token, session.get("csrf_token", "")):
            abort(400, description="Invalid or missing CSRF token.")

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self' https: data:; img-src 'self' https: data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    response.headers["Cache-Control"] = "no-store" if request.path.startswith(('/account', '/staff', '/manager', '/api/')) else "private, max-age=0"
    if request.is_secure or app.config["SESSION_COOKIE_SECURE"]:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

def rate_limit(key, limit=8, window=300):
    now = time.time()
    con = db()
    con.execute("DELETE FROM rate_limits WHERE ts < ?", (now-86400,))
    count = con.execute("SELECT COUNT(*) FROM rate_limits WHERE key=? AND ts>=?", (key, now-window)).fetchone()[0]
    if count >= limit:
        con.commit()
        abort(429, description="Too many attempts. Please wait and try again.")
    con.execute("INSERT INTO rate_limits(key,ts) VALUES(?,?)", (key, now))
    con.commit()

def staff_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("staff_id"):
                return redirect(url_for("manager_login" if request.path.startswith("/manager") else "staff_login"))
            row = db().execute("SELECT id,username,role,active FROM staff WHERE id=?", (session["staff_id"],)).fetchone()
            if not row or not row["active"]:
                session.clear(); abort(403)
            if roles and row["role"] not in roles: abort(403)
            g.staff = row
            return fn(*args, **kwargs)
        return wrapped
    return decorator

def audit(action, detail):
    db().execute("INSERT INTO audit_log(staff_username,action,detail,created_at) VALUES(?,?,?,?)",
                 (g.staff["username"], action, detail[:300], datetime.utcnow().isoformat(timespec="seconds")))
    db().commit()

def menu_for_view():
    # Read the menu with constant query count instead of one review query per product.
    con = db()
    states = {r['item_id']:r for r in con.execute('SELECT * FROM menu_state')}
    ratings = {r['item_id']:r for r in con.execute(
        'SELECT item_id,AVG(rating) avg_rating,COUNT(*) review_count FROM reviews GROUP BY item_id')}
    out=[]
    for row in con.execute('SELECT data FROM products ORDER BY id'):
        item=json.loads(row['data'])
        state=states.get(item['id'])
        if state:
            item['available']=bool(state['available'])
            item['price']=state['price']
        rating=ratings.get(item['id'])
        item['rating']=round(rating['avg_rating'],1) if rating and rating['avg_rating'] is not None else None
        item['review_count']=rating['review_count'] if rating else 0
        out.append(item)
    return out

def today(): return (datetime.utcnow()+timedelta(hours=5)).date()
def valid_slots(day):
    try: d=date.fromisoformat(day)
    except (ValueError,TypeError): return []
    if not today() <= d <= today()+timedelta(days=7): return []
    now=(datetime.utcnow()+timedelta(hours=5)).strftime('%H:%M')
    return [day+' '+s for s in SLOT_TIMES if d!=today() or s[:5]>now]
def slot_counts():
    rows=db().execute("SELECT pickup_slot,COUNT(*) n FROM orders WHERE status != 'Cancelled' GROUP BY pickup_slot").fetchall()
    return {r["pickup_slot"]:r["n"] for r in rows}

@app.get('/health')
def health_check():
    try:
        db().execute('SELECT 1').fetchone()
    except sqlite3.Error:
        return jsonify(status='unhealthy'),503
    return jsonify(status='ok', storage='sqlite-prototype', payment='demo')

@app.get("/")
def home():
    return render_template("index.html", student=session.get("student_name"),student_id=session.get("student_id"), menu=menu_for_view(), slots=SLOT_TIMES, slot_capacity=SLOT_CAPACITY,
                           csrf=session["csrf_token"], categories=[r[0] for r in db().execute("SELECT name FROM categories")], today=today().isoformat(), maxday=(today()+timedelta(days=7)).isoformat())

@app.get('/api/favourites')
def student_favourites():
    sid=session.get('student_id')
    if not sid: return jsonify(error='Please sign in.'),401
    ids=[r[0] for r in db().execute('SELECT item_id FROM favourites WHERE student_id=?',(sid,))]
    return jsonify(ids=ids)

@app.get('/api/notifications')
def student_notifications():
    sid=session.get('student_id')
    if not sid: return jsonify(error='Sign in required.'),401
    con=db()
    prefs=con.execute('SELECT notification_opt_in FROM students WHERE id=?',(sid,)).fetchone()
    if not prefs or not prefs['notification_opt_in']: return jsonify(notifications=[])
    rows=con.execute("""SELECT id,kind,title,message,created_at,read_at
                        FROM student_notifications WHERE student_id=?
                        ORDER BY id DESC LIMIT 100""",(sid,)).fetchall()
    response=jsonify(notifications=[{'id':f"notice:{r['id']}",'title':r['title'],
                     'message':r['message'],'at':r['created_at'],'kind':r['kind'],
                     'read':r['read_at'] is not None} for r in rows])
    response.headers['Cache-Control']='no-store'
    return response

@app.post('/api/notifications/read')
def mark_student_notifications_read():
    sid=session.get('student_id')
    if not sid: return jsonify(error='Sign in required.'),401
    con=db()
    con.execute('UPDATE student_notifications SET read_at=? WHERE student_id=? AND read_at IS NULL',
                (datetime.utcnow().isoformat(timespec='seconds'),sid))
    con.commit()
    return jsonify(ok=True)

def notify_student(con,sid,kind,title,message):
    if sid:
        con.execute('INSERT INTO student_notifications(student_id,kind,title,message,created_at) VALUES (?,?,?,?,?)',
                    (sid,kind,title,message,datetime.utcnow().isoformat(timespec='seconds')))

@app.get("/api/slots")
def api_slots():
    counts=slot_counts()
    return jsonify([{"slot":s,"remaining":max(0,SLOT_CAPACITY-counts.get(s,0)),
                     "available":counts.get(s,0)<SLOT_CAPACITY} for s in valid_slots(request.args.get("day",today().isoformat()))])

@app.post("/api/orders")
def create_order():
    if not session.get("student_id") or session.get("staff_id"):
        return jsonify(error="Please sign in with your student account before placing an order.", login_url="/student/auth"), 401
    rate_limit("order:"+(request.remote_addr or "unknown"), limit=12, window=300)
    data=request.get_json(silent=True)
    if data is None: data={}
    if not isinstance(data, dict):
        return jsonify(error="Invalid request format."),400
    student_row=db().execute('SELECT username,display_name FROM students WHERE id=?',(session['student_id'],)).fetchone()
    if not student_row: return jsonify(error='Student account is no longer active.'),401
    name=(student_row['display_name'] or student_row['username']).strip()
    student_ref=str(data.get("student_ref","")).strip()[:40]
    slot=str(data.get("slot",""))
    language=str(data.get("language","en"))[:5]
    payment=str(data.get("payment","test"))
    items=data.get("items",[])
    if not (2 <= len(name) <= 70) or slot not in valid_slots(slot[:10]) or payment not in ("test","counter","debt") or (payment=="debt" and not session.get("student_id")):
        return jsonify(error="Please check your name, pickup slot and payment choice."),400
    if not isinstance(items,list) or not 1 <= len(items) <= 12:
        return jsonify(error="Your cart is empty or contains too many different items."),400
    con=db()
    con.execute("BEGIN IMMEDIATE")
    current=menu_for_view()
    catalog={x["id"]:x for x in current}
    clean=[]; total=0; seen=set()
    for entry in items:
        try:
            item_id=int(entry.get("id")); qty=int(entry.get("qty"))
        except (TypeError,ValueError,AttributeError):
            return jsonify(error="Invalid cart item."),400
        if item_id in seen: return jsonify(error="Duplicate item"),400
        seen.add(item_id)
        item=catalog.get(item_id)
        if not item or not item["available"] or qty < 1 or qty > 8:
            return jsonify(error="A selected meal is unavailable or has an invalid quantity."),409
        total += item["price"]*qty
        clean.append({"id":item_id,"name":item["name"],"qty":qty,"unit_price":item["price"]})
    count=con.execute("SELECT COUNT(*) FROM orders WHERE pickup_slot=? AND status != 'Cancelled'",(slot,)).fetchone()[0]
    if count >= SLOT_CAPACITY:
        con.rollback()
        return jsonify(error="This pickup slot is full. Please choose another time."),409
    if not stock_check_and_reserve(con, clean):
        con.rollback()
        return jsonify(error='Insufficient stock for one or more selected meals.'),409
    code="CB-"+secrets.token_hex(3).upper()
    lookup=secrets.token_urlsafe(8)
    import hashlib, json
    lookup_hash=hashlib.sha256(lookup.encode()).hexdigest()
    con.execute("""INSERT INTO orders(order_code,lookup_hash,customer_name,student_ref,language,pickup_slot,
                items_json,total,status,payment_mode,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (code,lookup_hash,name,student_ref,language,slot,json.dumps(clean),total,"Received",payment,
                 datetime.utcnow().isoformat(timespec="seconds")))
    oid=con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.execute("UPDATE orders SET student_id=?,payment_state=? WHERE id=?",(session.get("student_id"), "demo_paid" if payment=="test" else "pending",oid))
    con.execute("INSERT INTO events VALUES (?,?,?)",(oid,"Received",datetime.utcnow().isoformat()))
    notify_student(con,session['student_id'],'order','Order confirmed',f'{code} · Received. Your order is in the kitchen queue.')
    con.commit()
    return jsonify(order_code=code, lookup_code=lookup, total=total,
                   payment_state="demo_paid" if payment=="test" else "pending", message="Order received. Keep your order code and private lookup code."),201

@app.get("/api/orders/<order_code>")
def order_status(order_code):
    rate_limit("track:"+(request.remote_addr or "unknown"), limit=30, window=300)
    import hashlib
    lookup=request.args.get("lookup","")
    if len(lookup)<6:
        return jsonify(error="Order code and private lookup code are required."),400
    row=db().execute("SELECT order_code,lookup_hash,pickup_slot,items_json,total,status,payment_state,created_at FROM orders WHERE order_code=?",
                     (order_code.upper(),)).fetchone()
    if not row or not secrets.compare_digest(row["lookup_hash"],hashlib.sha256(lookup.encode()).hexdigest()):
        return jsonify(error="Order not found. Check both codes and try again."),404
    import json
    return jsonify(order_code=row["order_code"],pickup_slot=row["pickup_slot"],items=json.loads(row["items_json"]),
                   total=row["total"],status=row["status"],payment_state=row["payment_state"],created_at=row["created_at"])

@app.get('/manager/login')
def manager_login():
    if session.get('staff_id'):
        row=db().execute('SELECT role,active FROM staff WHERE id=?',(session['staff_id'],)).fetchone()
        if row and row['role']=='manager' and row['active']: return redirect('/manager')
    return render_template('staff_login.html',csrf=session['csrf_token'],login_role='manager')

@app.post('/manager/login')
def manager_login_post():
    return authenticate_staff('manager')

@app.get('/manager')
@staff_required('manager')
def manager_dashboard():
    return staff_dashboard_content()

@app.get("/staff/login")
def staff_login():
    if session.get("staff_id"):
        if db().execute("SELECT 1 FROM staff WHERE id=? AND active=1 AND role='staff'",(session["staff_id"],)).fetchone(): return redirect(url_for("staff_dashboard"))
        session.pop("staff_id",None)
    return render_template("staff_login.html",csrf=session["csrf_token"],login_role='staff')

@app.post("/staff/login")
def staff_login_post():
    return authenticate_staff('staff')

def authenticate_staff(role):
    rate_limit("staff-login:"+(request.remote_addr or "unknown"), limit=5, window=600)
    username=request.form.get("username","").strip()[:80]
    password=request.form.get("password","")
    row=db().execute("SELECT * FROM staff WHERE username=? AND role=? AND active=1",(username,role)).fetchone()
    if not row or not check_password_hash(row["password_hash"],password):
        time.sleep(0.35)
        flash("Login details are incorrect or the account is inactive.","error")
        return redirect('/manager/login' if role=='manager' else '/staff/login',code=303)
    session.clear()
    session.permanent=True
    session["staff_id"]=row["id"]
    session["csrf_token"]=secrets.token_urlsafe(32)
    return redirect('/manager' if role=='manager' else '/staff')

@app.post("/staff/logout")
@staff_required()
def staff_logout():
    session.clear()
    return redirect(url_for("home"))

@app.get("/staff")
@staff_required('staff')
def staff_dashboard():
    return staff_dashboard_content()

def staff_dashboard_content():
    rows=db().execute("SELECT * FROM orders ORDER BY id DESC LIMIT 100").fetchall()
    import json
    orders=[]
    for r in rows:
        o=dict(r); o["items"]=json.loads(o["items_json"]); orders.append(o)
    menu=menu_for_view()
    logs=db().execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 15").fetchall()
    counts=slot_counts()
    con=db()
    inventory={r['item_id']:dict(r) for r in con.execute('SELECT * FROM inventory')}
    requests=[dict(r) for r in con.execute('SELECT * FROM product_requests ORDER BY id DESC LIMIT 50')]
    help_requests=[dict(r) for r in con.execute('SELECT h.*,o.order_code FROM order_help h JOIN orders o ON o.id=h.order_id ORDER BY h.id DESC LIMIT 100')]
    timer_rows=order_timer_rows(con)
    metrics=analytics_numbers(con) if g.staff['role']=='manager' else None
    return render_template("staff_dashboard.html",orders=orders,menu=menu,logs=logs,counts=counts,
                           inventory=inventory,product_requests=requests,help_requests=help_requests,timer_rows=timer_rows,analytics=metrics,
                           slots=SLOT_TIMES,capacity=SLOT_CAPACITY,csrf=session["csrf_token"],staff=g.staff, categories=[r[0] for r in db().execute("SELECT name FROM categories")], feedback=db().execute("SELECT * FROM feedback ORDER BY id DESC LIMIT 50").fetchall())

@app.post("/staff/order/<int:order_id>/status")
@staff_required("staff")
def staff_update_order(order_id):
    status=request.form.get("status","")
    allowed={"Received","Preparing","Ready","Collected","Cancelled"}
    if status not in allowed: abort(400)
    con=db()
    con.execute("BEGIN IMMEDIATE")
    row=con.execute("SELECT id,order_code,status,lookup_hash,payment_state,payment_mode,student_id FROM orders WHERE id=?",(order_id,)).fetchone()
    if not row: abort(404)
    transitions={"Received":{"Preparing","Cancelled"},"Preparing":{"Ready","Cancelled"},"Ready":{"Collected"}}
    if status not in transitions.get(row["status"],set()): abort(400, description="Invalid order transition")
    if status=='Collected':
        if row['payment_state'] not in ('demo_paid','paid','credit_approved'): abort(400,description='Payment or credit approval required before pickup')
        import hashlib
        presented=request.form.get('pickup_code','').strip()
        matching_lookup=secrets.compare_digest(row['lookup_hash'],hashlib.sha256(presented.encode()).hexdigest())
        matching_qr=verify_signed_pickup(app,presented,row)
        if not (matching_lookup or matching_qr): abort(400,description='Incorrect or expired pickup code')
    cur=con.execute("UPDATE orders SET status=? WHERE id=? AND status=?",(status,order_id,row["status"]))
    if cur.rowcount!=1: abort(409)
    con.execute("INSERT INTO events VALUES (?,?,?)",(order_id,status,datetime.utcnow().isoformat()))
    if status=='Cancelled':
        details=con.execute('SELECT items_json FROM orders WHERE id=?',(order_id,)).fetchone()
        restock_cancelled_order(con,json.loads(details['items_json']))
    owner=con.execute('SELECT student_id FROM orders WHERE id=?',(order_id,)).fetchone()
    titles={'Preparing':'Your meal is being prepared','Ready':'Your order is ready for pickup','Collected':'Order collected','Cancelled':'Order cancelled'}
    notify_student(con,owner['student_id'] if owner else None,'order',titles.get(status,status),f"{row['order_code']} · {status}")
    con.commit()
    audit("order_status",f"{row['order_code']} -> {status}")
    flash(f"{row['order_code']} updated.","success")
    return redirect('/staff#orders')

@app.post('/staff/menu/<int:item_id>')
@staff_required('staff')
def staff_update_menu(item_id):
    con=db()
    if not con.execute('SELECT 1 FROM menu_state WHERE item_id=?',(item_id,)).fetchone(): abort(404)
    available=int(request.form.get('available')=='1')
    if available:
        tracked=con.execute('SELECT quantity FROM inventory WHERE item_id=?',(item_id,)).fetchone()
        if tracked is not None and tracked['quantity']==0:
            abort(409,description='This item has zero tracked stock. Add stock first.')
    con.execute('UPDATE menu_state SET available=? WHERE item_id=?',(available,item_id))
    audit('availability',f'item {item_id}: '+('available' if available else 'sold out'))
    flash('Availability saved successfully.','success')
    return redirect('/staff#menu-admin')

@app.post('/manager/category')
@staff_required('manager')
def category_add():
    name=request.form.get('name','').strip()[:60]
    if not name: abort(400)
    con=db()
    con.execute('INSERT OR IGNORE INTO categories VALUES (?)',(name,))
    audit('category',name)
    flash('Category saved. Select it in the product editor.','success')
    return redirect('/manager#menu-admin')

@app.post('/manager/product/<int:item_id>')
@staff_required('manager')
def product_save(item_id):
    f=request.form; con=db(); con.execute('BEGIN IMMEDIATE')
    row=con.execute('SELECT data FROM products WHERE id=?',(item_id,)).fetchone()
    if item_id and not row: abort(404)
    item=json.loads(row[0]) if row else dict(tags=[],diet=[],allergens=[],available=False,image='')
    try:
        price=int(f['price']); minutes=int(f['time']); kcal=int(f['kcal']) if f.get('kcal') else None; protein=int(f['protein']) if f.get('protein') else None
        if not 1000<=price<=500000 or not 1<=minutes<=120 or any(v is not None and not 0<=v<=5000 for v in (kcal,protein)): raise ValueError()
    except (ValueError,KeyError): abort(400)
    name=f.get('name','').strip()[:100]; cat=f.get('category','')
    if not name or not con.execute('SELECT 1 FROM categories WHERE name=?',(cat,)).fetchone(): abort(400)
    image=f.get('image','').strip()
    if image and not (image.startswith('https://') or (image.startswith('/static/images/') and image.rsplit('/',1)[-1].replace('-','').replace('_','').replace('.','').isalnum() and '..' not in image)): abort(400,description='Use a bundled image path or HTTPS image URL')
    item_id=item_id or con.execute('SELECT COALESCE(MAX(id),0)+1 FROM products').fetchone()[0]
    item.update(id=item_id,name=name,category=cat,price=price,time=minutes,kcal=kcal,protein=protein,description=f.get('description','')[:500],ingredients=f.get('ingredients','')[:500],allergens=[x.strip() for x in f.get('allergens','').split(',') if x.strip()],image=image)
    con.execute('INSERT OR REPLACE INTO products VALUES (?,?)',(item_id,json.dumps(item)))
    # Do not silently mark an edited product as unavailable.
    con.execute('INSERT INTO menu_state(item_id,available,price) VALUES (?,?,?) '
                'ON CONFLICT(item_id) DO UPDATE SET price=excluded.price',
                (item_id,1,price))
    audit('product',f'{item_id}: {name}; price {price}')
    flash(f'{name} saved successfully.','success')
    return redirect('/manager#menu-admin')

@app.post('/feedback')
def feedback_add():
    sid=session.get('student_id')
    if not sid:
        return redirect('/student/auth?mode=login&next=feedback',code=303)
    rate_limit('feedback-student:'+str(sid),5,300)
    try: rating=int(request.form.get('rating','0'))
    except (ValueError,TypeError): abort(400)
    kind=request.form.get('kind','experience').strip()
    if kind not in ('experience','menu','suggestion','issue'): abort(400)
    message=request.form.get('message','').strip()
    if not 1<=rating<=5 or not 8<=len(message)<=1000: abort(400)
    con=db()
    con.execute('INSERT INTO feedback(rating,message,created_at,student_id,kind) VALUES (?,?,?,?,?)',
                (rating,message,datetime.utcnow().isoformat(timespec='seconds'),sid,kind))
    notify_student(con,sid,'feedback','Feedback received','Thanks for sharing your campus dining feedback. Our team can review it in the manager dashboard.')
    con.commit()
    return redirect('/?feedback=sent#feedback',code=303)

@app.post('/manager/feedback/<int:feedback_id>/reply')
@staff_required('manager')
def manager_feedback_reply(feedback_id):
    reply=request.form.get('reply','').strip()
    if not 2<=len(reply)<=1000: abort(400)
    con=db()
    row=con.execute('SELECT student_id FROM feedback WHERE id=?',(feedback_id,)).fetchone()
    if not row: abort(404)
    con.execute('UPDATE feedback SET reply=?,replied_at=? WHERE id=?',
                (reply,datetime.utcnow().isoformat(timespec='seconds'),feedback_id))
    notify_student(con,row['student_id'],'feedback_reply','AUT Dining replied to your feedback',reply)
    con.commit()
    audit('feedback_reply',f'Replied to feedback #{feedback_id}')
    return redirect('/manager#feedback',code=303)

@app.route('/student/auth', methods=['GET', 'POST'])
def student_auth():
    """Separate registration and login; never trust role supplied by the browser."""
    if request.method == 'GET':
        mode = request.args.get('mode', 'login')
        if mode not in ('login', 'register'): mode = 'login'
        return render_template('account.html', auth=True, auth_mode=mode, csrf=session['csrf_token'])
    mode = request.form.get('mode', '').strip()
    if mode not in ('login', 'register'): abort(400)
    rate_limit('student-auth:' + (request.remote_addr or ''), 10, 600)
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    if not (3 <= len(username) <= 40 and re.fullmatch(r'[A-Za-z0-9_.-]+', username)):
        flash('Username must be 3–40 letters, numbers, dots, underscores or dashes.', 'error')
        return redirect('/student/auth?mode=' + mode, code=303)
    if mode == 'register':
        university_id = request.form.get('university_id', '').strip().upper()
        first = request.form.get('first_name', '').strip()
        last = request.form.get('last_name', '').strip()
        faculty = request.form.get('faculty', '').strip()
        section = request.form.get('section', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip().lower()
        year_str = request.form.get('study_year', '').strip()
        if not (4 <= len(university_id) <= 32 and re.fullmatch(r'[A-Z0-9-]+', university_id)):
            flash('Enter a valid Student ID (4–32 letters, digits or dashes).', 'error')
            return redirect('/student/auth?mode=register', code=303)
        if any(not (2 <= len(v) <= limit) for v,limit in ((first,60),(last,60),(faculty,100),(section,40))):
            flash('Complete your name, faculty and section.', 'error')
            return redirect('/student/auth?mode=register', code=303)
        if not re.fullmatch(r'\+?[0-9 ()-]{9,22}', phone) or len(re.sub(r'\D', '', phone)) < 9:
            flash('Enter a valid phone number.', 'error')
            return redirect('/student/auth?mode=register', code=303)
        if email and (len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email)):
            flash('Enter a valid email address.', 'error')
            return redirect('/student/auth?mode=register', code=303)
        if year_str not in ('1','2','3','4','5','6'):
            flash('Select your study year.', 'error')
            return redirect('/student/auth?mode=register', code=303)
        if not (12 <= len(password) <= 128 and password == request.form.get('confirm_password')):
            flash('Password must contain at least 12 characters and match its confirmation.', 'error')
            return redirect('/student/auth?mode=register', code=303)
        con = db()
        try:
            con.execute("""INSERT INTO students(username,password_hash,display_name,university_id,first_name,last_name,
                faculty,section,phone,email,study_year) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (username, generate_password_hash(password), first+' '+last, university_id, first, last,
                 faculty, section, phone, email or None, int(year_str)))
            con.commit()
        except sqlite3.IntegrityError:
            flash('Username, Student ID or email is already registered.', 'error')
            return redirect('/student/auth?mode=register', code=303)
        row=con.execute('SELECT id,username,display_name FROM students WHERE username=?',(username,)).fetchone()
    else:
        row=db().execute('SELECT id,username,display_name,password_hash FROM students WHERE username=? COLLATE NOCASE OR university_id=?',
                         (username,username.upper())).fetchone()
        if not row or not check_password_hash(row['password_hash'],password):
            flash('Incorrect username / Student ID or password.', 'error')
            return redirect('/student/auth?mode=login', code=303)
    # Fresh cookie values; staff/manager session is never retained after student authentication.
    session.clear()
    session.update(student_id=row['id'],student_name=row['display_name'] or row['username'],csrf_token=secrets.token_urlsafe(32))
    session.permanent=True
    return redirect('/account',code=303)

@app.post('/student/logout')
def student_logout():
    if not session.get('student_id'): return redirect('/student/auth?mode=login',code=303)
    session.clear()
    return redirect('/',code=303)

@app.get('/account')
def account():
    sid=session.get('student_id')
    if not sid: return redirect('/student/auth')
    con=db()
    student=con.execute('SELECT id,username,display_name,bio,preferred_language,notification_opt_in,avatar_theme,university_id,first_name,last_name,faculty,section,phone,email,study_year FROM students WHERE id=?',(sid,)).fetchone()
    if not student:
        session.clear(); return redirect('/student/auth')
    orders=[dict(r) for r in con.execute('SELECT * FROM orders WHERE student_id=? ORDER BY id DESC LIMIT 100',(sid,))]
    # One event query for the account view instead of a separate query for every order.
    from collections import defaultdict
    order_events = defaultdict(list)
    if orders:
        ids = [o['id'] for o in orders]
        placeholders = ','.join('?' for _ in ids)
        for e in con.execute(f'SELECT order_id,status,at FROM events WHERE order_id IN ({placeholders}) ORDER BY at', ids):
            order_events[e['order_id']].append({'status': e['status'], 'at': e['at']})
    for o in orders:
        o['items']=json.loads(o['items_json'])
        o['events']=order_events[o['id']]
    fav={r[0] for r in con.execute('SELECT item_id FROM favourites WHERE student_id=?',(sid,))}
    reviews=[dict(r) for r in con.execute("SELECT r.item_id,r.rating,r.message,p.data FROM reviews r JOIN products p ON p.id=r.item_id WHERE r.student_id=? ORDER BY r.item_id",(sid,))]
    for r in reviews:
        r['product_name']=json.loads(r.pop('data'))['name']
    paid=sum(o['total'] for o in orders if o['payment_state'] in ('demo_paid','paid') and o['status']!='Cancelled')
    debt=sum(o['total'] for o in orders if o['payment_state']=='credit_approved' and o['status']!='Cancelled')
    maybe_create_reminders(con,sid,notify_student)
    recent_notifications=[dict(n) for n in con.execute('SELECT kind,title,message,created_at,read_at FROM student_notifications WHERE student_id=? ORDER BY id DESC LIMIT 30',(sid,))]
    help_tickets=[dict(x) for x in con.execute('SELECT h.*,o.order_code FROM order_help h JOIN orders o ON o.id=h.order_id WHERE h.student_id=? ORDER BY h.id DESC LIMIT 50',(sid,))]
    for o in orders:
        o['estimate_minutes']=estimate_wait(con,o,menu_for_view())
    return render_template('account.html',auth=False,csrf=session['csrf_token'],orders=orders,notifications=recent_notifications,help_tickets=help_tickets,
            menu=[m for m in menu_for_view() if m['id'] in fav], debt=debt, paid=paid,
            student_profile=dict(student), reviews=reviews,
            completed=sum(o['status']=='Collected' for o in orders))

@app.post('/account/orders/<int:order_id>/cancel')
def cancel_student_order(order_id):
    """Cancel only a signed-in student's own order before kitchen preparation."""
    sid=session.get('student_id')
    if not sid: abort(403)
    con=db()
    con.execute('BEGIN IMMEDIATE')
    row=con.execute('SELECT status,payment_state,order_code,items_json FROM orders WHERE id=? AND student_id=?',
                    (order_id,sid)).fetchone()
    if not row: abort(404)
    if row['status']!='Received':
        abort(409,description='Kitchen preparation already started or order was closed.')
    restock_cancelled_order(con,json.loads(row['items_json']))
    # No automatic refund exists in demo mode. Log the cancellation for staff reconciliation.
    con.execute("UPDATE orders SET status='Cancelled' WHERE id=? AND student_id=? AND status='Received'",(order_id,sid))
    con.execute('INSERT INTO events VALUES (?,?,?)',(order_id,'Cancelled',datetime.utcnow().isoformat()))
    notify_student(con,sid,'order','Order cancelled',f"{row['order_code']} · Cancelled")
    con.commit()
    flash('Order cancelled. If you paid at the counter, contact staff for reconciliation.','success')
    return redirect('/account#orders',code=303)

@app.post('/favourite/<int:item_id>')
def favourite(item_id):
    sid=session.get('student_id')
    if not sid: return redirect('/student/auth')
    con=db()
    if not con.execute('SELECT 1 FROM products WHERE id=?',(item_id,)).fetchone(): abort(404)
    if con.execute('DELETE FROM favourites WHERE student_id=? AND item_id=?',(sid,item_id)).rowcount==0:
        con.execute('INSERT INTO favourites VALUES (?,?)',(sid,item_id)); saved=True
    else: saved=False
    product=con.execute('SELECT data FROM products WHERE id=?',(item_id,)).fetchone()
    food_name=json.loads(product['data']).get('name','Meal') if product else 'Meal'
    notify_student(con,sid,'favourite','Saved to wishlist' if saved else 'Removed from wishlist',
                   f'{food_name} ' + ('was saved.' if saved else 'was removed.'))
    con.commit()
    if request.accept_mimetypes.best=='application/json': return jsonify(saved=saved)
    return redirect('/#menu')

@app.post('/review/<int:item_id>')
def review(item_id):
    sid=session.get('student_id')
    if not sid: abort(403)
    con=db(); eligible=any(any(i['id']==item_id for i in json.loads(r[0])) for r in con.execute("SELECT items_json FROM orders WHERE student_id=? AND status='Collected'",(sid,)))
    if not eligible: abort(403)
    try: rating=int(request.form.get('rating','0'))
    except ValueError: abort(400)
    if not 1<=rating<=5: abort(400)
    con.execute('INSERT OR REPLACE INTO reviews VALUES (?,?,?,?)',(sid,item_id,rating,request.form.get('message','')[:500])); con.commit(); return redirect('/account')

@app.post('/staff/payment/<int:oid>')
@staff_required('staff')
def payment_confirm(oid):
    con=db(); con.execute("BEGIN IMMEDIATE"); row=con.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
    if not row or row['status']=='Cancelled': abort(400)
    action=request.form.get('action'); ref=request.form.get('reference','').strip()[:100]
    if action=='credit' and row['payment_mode']=='debt' and row['payment_state']=='pending' and row['student_id']: state='credit_approved'
    elif action=='paid' and row['payment_state'] in ('pending','credit_approved','unverified') and row['payment_mode']!='test' and ref: state='paid'
    else: abort(400)
    con.execute('UPDATE orders SET payment_state=? WHERE id=?',(state,oid))
    if row['student_id']:
        title='Payment confirmed' if state=='paid' else 'Canteen credit approved'
        message=(f'{row["order_code"]} · Payment received at the counter.' if state=='paid' else f'{row["order_code"]} · Canteen credit approved for this demo order.')
        notify_student(con,row['student_id'],'payment',title,message)
    audit('payment',f'{oid}: {state}; {ref}')
    flash('Payment status updated.','success')
    return redirect('/staff#orders')


@app.post('/account/profile')
def update_student_profile():
    sid = session.get('student_id')
    if not sid: abort(403)
    name = request.form.get('display_name','').strip()
    bio = request.form.get('bio','').strip()
    lang = request.form.get('preferred_language','en')
    theme = request.form.get('avatar_theme','sage')
    notifications = 1 if request.form.get('notification_opt_in')=='1' else 0
    if not 2 <= len(name) <= 70 or len(bio)>160 or lang not in ('en','uz','ru') or theme not in ('sage','coral','lavender'):
        abort(400, description='Please check your profile details.')
    db().execute('''UPDATE students SET display_name=?,bio=?,preferred_language=?,avatar_theme=?,notification_opt_in=? WHERE id=?''',
                 (name,bio,lang,theme,notifications,sid))
    db().commit()
    session['student_name']=name
    flash('Profile updated successfully.','success')
    return redirect('/account#settings',code=303)

@app.post('/account/password')
def change_student_password():
    sid=session.get('student_id')
    if not sid: abort(403)
    rate_limit('password:'+(request.remote_addr or 'unknown'), 5, 600)
    current=request.form.get('current_password','')
    new=request.form.get('new_password','')
    if len(new)<12 or len(new)>128:
        flash('New password must be between 12 and 128 characters.','error')
        return redirect('/account#security',code=303)
    row=db().execute('SELECT password_hash FROM students WHERE id=?',(sid,)).fetchone()
    if not row or not check_password_hash(row['password_hash'],current):
        flash('Current password is incorrect.','error')
        return redirect('/account#security',code=303)
    db().execute('UPDATE students SET password_hash=? WHERE id=?',(generate_password_hash(new),sid))
    db().commit()
    # Keep current session but rotate CSRF token after credential change.
    session['csrf_token']=secrets.token_urlsafe(32)
    flash('Password changed. Sign out of other devices if you shared your password.','success')
    return redirect('/account#security',code=303)

@app.get('/api/my-orders')
def my_order_list():
    sid=session.get('student_id')
    if not sid: return jsonify(error='Please sign in.'),401
    maybe_create_reminders(db(),sid,notify_student)
    rows=db().execute('''SELECT order_code,pickup_slot,total,status,payment_mode,payment_state,created_at
                         FROM orders WHERE student_id=? ORDER BY id DESC LIMIT 50''',(sid,)).fetchall()
    response=jsonify(orders=[dict(r) for r in rows])
    response.headers['Cache-Control']='no-store'
    return response


def engineering_numbers():
    # Compute observational results; do not insert synthetic measurements.
    rows=db().execute('''SELECT o.id,o.status,o.created_at,o.pickup_slot,o.total,
                   e.status event_status,e.at event_at
                   FROM orders o LEFT JOIN events e ON e.order_id=o.id ORDER BY o.id,e.at''').fetchall()
    summaries={}
    for r in rows:
        item=summaries.setdefault(r['id'],dict(status=r['status'],created_at=r['created_at'],pickup_slot=r['pickup_slot'],total=r['total'],events={}))
        if r['event_status'] and r['event_status'] not in item['events']:
            item['events'][r['event_status']]=r['event_at']
    def delta(x,y):
        try: return round((datetime.fromisoformat(y)-datetime.fromisoformat(x)).total_seconds()/60,1)
        except (ValueError,TypeError): return None
    prep=[]; fulfillment=[]
    for v in summaries.values():
        e=v['events']
        d=delta(e.get('Preparing'),e.get('Ready'))
        if d is not None and d>=0: prep.append(d)
        d=delta(e.get('Received'),e.get('Collected'))
        if d is not None and d>=0: fulfillment.append(d)
    active=[v for v in summaries.values() if v['status']!='Cancelled']
    statuses={s:sum(v['status']==s for v in summaries.values()) for s in ('Received','Preparing','Ready','Collected','Cancelled')}
    return dict(orders=len(summaries),active=len(active),statuses=statuses,
                prep_samples=len(prep),avg_prep=round(sum(prep)/len(prep),1) if prep else None,
                fulfillment_samples=len(fulfillment),avg_fulfillment=round(sum(fulfillment)/len(fulfillment),1) if fulfillment else None,
                revenue_demo=sum(v['total'] for v in summaries.values() if v['status']=='Collected'),
                slot_capacity=SLOT_CAPACITY, observations=list(summaries.values()),prep_times=prep,fulfillment_times=fulfillment)

@app.get('/manager/engineering')
@staff_required('manager')
def engineering_dashboard():
    metrics=engineering_numbers()
    feedback=db().execute('SELECT COUNT(*) n,AVG(rating) avg FROM feedback').fetchone()
    return render_template('engineering.html', metrics=metrics,feedback_count=feedback['n'],
        feedback_avg=round(feedback['avg'],2) if feedback['avg'] else None,csrf=session['csrf_token'])

@app.get('/manager/engineering.csv')
@staff_required('manager')
def engineering_csv():
    import io, csv
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow(['order_sequence','pickup_slot','status','event','utc_timestamp'])
    rows=db().execute('''SELECT o.id, o.pickup_slot,o.status,e.status event,e.at timestamp
                         FROM orders o LEFT JOIN events e ON e.order_id=o.id ORDER BY o.id,e.at''')
    for r in rows:
        writer.writerow([r['id'],r['pickup_slot'],r['status'],r['event'] or '',r['timestamp'] or ''])
    response=Response(buf.getvalue(),mimetype='text/csv; charset=utf-8')
    response.headers['Content-Disposition']='attachment; filename=campusbite_engineering_events.csv'
    response.headers['Cache-Control']='no-store'
    return response

@app.errorhandler(400)
def bad_request(e): return render_template("error.html",code=400,message=getattr(e,"description","Invalid request.")),400
@app.errorhandler(403)
def forbidden(e): return render_template("error.html",code=403,message="You do not have permission to access this staff resource."),403
@app.errorhandler(404)
def not_found(e): return render_template("error.html",code=404,message="The page or order could not be found."),404
@app.errorhandler(409)
def conflict(e): return render_template("error.html",code=409,message=getattr(e,"description","This action is no longer possible.")),409
@app.errorhandler(429)
def too_many(e): return render_template("error.html",code=429,message="Too many requests. Please wait before trying again."),429

register_operations(app,db,staff_required,audit)
register_student_features(app,db,staff_required,audit,menu_for_view,notify_student)

with app.app_context():
    init_db()

if __name__ == "__main__":
    # Local development only. Use a production WSGI server and HTTPS for deployment.
    app.run(host=os.environ.get("HOST","0.0.0.0"), port=int(os.environ.get("PORT","5000")), debug=False)
