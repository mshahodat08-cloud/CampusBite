"""Optional CampusBite kitchen operations features (demo data, SQLite).

Permissions enforced on each route; never rely on UI visibility for security.
"""
import json
from datetime import datetime, timedelta
from flask import request, jsonify, render_template_string, redirect, flash, session, abort, g

def init_operations_db(con):
    con.execute("""CREATE TABLE IF NOT EXISTS inventory (
        item_id INTEGER PRIMARY KEY, quantity INTEGER NOT NULL CHECK(quantity>=0),
        low_threshold INTEGER NOT NULL DEFAULT 5 CHECK(low_threshold>=0),
        updated_at TEXT NOT NULL)""")
    con.execute("""CREATE TABLE IF NOT EXISTS product_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        staff_id INTEGER NOT NULL, item_name TEXT NOT NULL,
        category TEXT NOT NULL, suggested_price INTEGER NOT NULL,
        description TEXT NOT NULL DEFAULT '', image TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
        manager_note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
        reviewed_at TEXT, reviewed_by INTEGER, product_id INTEGER)""")
    con.execute('CREATE INDEX IF NOT EXISTS idx_product_requests_status ON product_requests(status,id)')
    con.commit()

def stock_check_and_reserve(con, items):
    """Return False if insufficient tracked stock; otherwise reserve quantities."""
    for item in items:
        row=con.execute('SELECT quantity FROM inventory WHERE item_id=?',(item['id'],)).fetchone()
        if row is not None and row['quantity'] < item['qty']:
            return False
    for item in items:
        con.execute('UPDATE inventory SET quantity=quantity-?,updated_at=? WHERE item_id=?',
                    (item['qty'],datetime.utcnow().isoformat(timespec='seconds'),item['id']))
        # When inventory is actively tracked, zero quantity disables new orders.
        con.execute('UPDATE menu_state SET available=0 WHERE item_id=? AND EXISTS '
                    '(SELECT 1 FROM inventory WHERE item_id=? AND quantity=0)',
                    (item['id'],item['id']))
    return True

def restock_cancelled_order(con, items):
    for item in items:
        con.execute('UPDATE inventory SET quantity=quantity+?,updated_at=? WHERE item_id=?',
                    (item['qty'],datetime.utcnow().isoformat(timespec='seconds'),item['id']))
        # Stock return does not automatically override a manually sold-out meal.

def order_timer_rows(con):
    rows=con.execute("""SELECT o.id,o.order_code,o.status,o.created_at,
        (SELECT e.at FROM events e WHERE e.order_id=o.id AND e.status='Preparing'
         ORDER BY e.at DESC LIMIT 1) AS preparation_started
        FROM orders o WHERE o.status IN ('Received','Preparing','Ready')
        ORDER BY o.id DESC LIMIT 100""").fetchall()
    result=[]
    now=datetime.utcnow()
    for row in rows:
        started=row['preparation_started'] if row['status'] in ('Preparing','Ready') else None
        try:
            elapsed=max(0,int((now-datetime.fromisoformat(started)).total_seconds()//60)) if started else None
        except (ValueError,TypeError):
            elapsed=None
        result.append(dict(id=row['id'],code=row['order_code'],status=row['status'],
                           started_at=started,elapsed_minutes=elapsed,late=elapsed is not None and elapsed>=15))
    return result

def analytics_numbers(con):
    # Demo order values are not verified revenue. Only paid and demo-paid totals counted.
    orders=con.execute("""SELECT id,items_json,total,status,payment_state,created_at FROM orders""").fetchall()
    now=datetime.utcnow()
    today=now.date().isoformat()
    today_orders=[o for o in orders if o['created_at'][:10]==today]
    products={}
    for o in orders:
        if o['status']=='Cancelled': continue
        try: items=json.loads(o['items_json'])
        except (ValueError,TypeError): continue
        for item in items:
            k=str(item.get('id'))
            row=products.setdefault(k,{'name':str(item.get('name','Meal')),'qty':0})
            row['qty']+=int(item.get('qty',0))
    top=sorted(products.values(),key=lambda r:r['qty'],reverse=True)[:5]
    daily={}
    for o in orders:
        day=o['created_at'][:10]
        daily[day]=daily.get(day,0)+1
    daily=sorted(daily.items())[-7:]
    prepared=con.execute("""SELECT a.order_id,a.at start_at,
        (SELECT b.at FROM events b WHERE b.order_id=a.order_id AND b.status='Ready'
         AND b.at>=a.at ORDER BY b.at LIMIT 1) end_at
        FROM events a WHERE a.status='Preparing'""").fetchall()
    spans=[]
    for row in prepared:
        if not row['end_at']: continue
        try:
            minutes=(datetime.fromisoformat(row['end_at'])-datetime.fromisoformat(row['start_at'])).total_seconds()/60
            if 0<=minutes<=1440: spans.append(minutes)
        except (ValueError,TypeError): pass
    return dict(total_orders=len(orders),today_orders=len(today_orders),
                active_orders=sum(o['status'] not in ('Collected','Cancelled') for o in orders),
                completed=sum(o['status']=='Collected' for o in orders),
                demo_paid_total=sum(o['total'] for o in orders if o['payment_state'] in ('paid','demo_paid')),
                low_stock=con.execute('SELECT COUNT(*) FROM inventory WHERE quantity<=low_threshold').fetchone()[0],
                average_preparation_minutes=round(sum(spans)/len(spans),1) if spans else None,
                preparation_samples=len(spans),popular=top,daily=daily)

def register_operations(app, db, staff_required, audit):
    @app.get('/staff/api/order-alerts')
    @staff_required('staff')
    def ops_order_alerts():
        try: after=int(request.args.get('after','0'))
        except ValueError: abort(400)
        if after<0: abort(400)
        con=db()
        latest=con.execute('SELECT COALESCE(MAX(id),0) FROM orders').fetchone()[0]
        rows=con.execute('SELECT id,order_code,created_at FROM orders WHERE id>? '
                         'ORDER BY id DESC LIMIT 20',(after,)).fetchall()
        return jsonify(latest_id=latest,orders=[dict(x) for x in reversed(rows)],
                       count=len(rows))

    @app.get('/staff/api/preparation')
    @staff_required('staff')
    def ops_preparation():
        return jsonify(orders=order_timer_rows(db()))

    @app.get('/staff/api/inventory')
    @staff_required('staff')
    def ops_inventory():
        return jsonify(items=[dict(x) for x in db().execute(
            'SELECT * FROM inventory ORDER BY item_id')])

    @app.post('/staff/inventory/<int:item_id>')
    @staff_required('staff')
    def ops_update_inventory(item_id):
        try:
            quantity=int(request.form.get('quantity',''))
            low=int(request.form.get('low_threshold',''))
        except ValueError: abort(400)
        if not 0<=quantity<=100000 or not 0<=low<=100000: abort(400)
        con=db()
        if not con.execute('SELECT id FROM products WHERE id=?',(item_id,)).fetchone(): abort(404)
        con.execute("""INSERT INTO inventory (item_id,quantity,low_threshold,updated_at)
            VALUES (?,?,?,?) ON CONFLICT(item_id) DO UPDATE SET quantity=excluded.quantity,
            low_threshold=excluded.low_threshold,updated_at=excluded.updated_at""",
            (item_id,quantity,low,datetime.utcnow().isoformat(timespec='seconds')))
        if quantity==0:
            con.execute('UPDATE menu_state SET available=0 WHERE item_id=?',(item_id,))
        audit('inventory',f'item {item_id}: qty {quantity}, low threshold {low}')
        flash('Stock level saved. If the item was sold out, mark it Available in the availability section.','success')
        return redirect('/staff#inventory')

    @app.get('/staff/api/product-requests')
    @staff_required('staff','manager')
    def ops_requests():
        con=db()
        rows=con.execute('SELECT * FROM product_requests ORDER BY id DESC LIMIT 100').fetchall()
        return jsonify(requests=[dict(x) for x in rows if g.staff['role']=='manager' or x['staff_id']==g.staff['id']])

    @app.post('/staff/product-request')
    @staff_required('staff')
    def ops_request_product():
        name=request.form.get('name','').strip()[:100]
        category=request.form.get('category','').strip()[:60]
        description=request.form.get('description','').strip()[:500]
        try: price=int(request.form.get('suggested_price',''))
        except ValueError: abort(400)
        con=db()
        if len(name)<2 or not 1000<=price<=500000 or not con.execute('SELECT 1 FROM categories WHERE name=?',(category,)).fetchone(): abort(400)
        image=request.form.get('image','').strip()
        if image and not (image.startswith('/static/images/') and '..' not in image and len(image)<200): abort(400)
        con.execute("""INSERT INTO product_requests (staff_id,item_name,category,suggested_price,
            description,image,created_at) VALUES (?,?,?,?,?,?,?)""",
            (g.staff['id'],name,category,price,description,image,datetime.utcnow().isoformat(timespec='seconds')))
        audit('product_request',f'Staff proposed: {name}')
        flash('Product request sent to Manager for review.','success')
        return redirect('/staff#product-requests')

    @app.post('/manager/product-request/<int:request_id>/review')
    @staff_required('manager')
    def ops_review_request(request_id):
        action=request.form.get('action','')
        if action not in ('approve','reject'): abort(400)
        note=request.form.get('note','').strip()[:500]
        con=db()
        con.execute('BEGIN IMMEDIATE')
        row=con.execute('SELECT * FROM product_requests WHERE id=?',(request_id,)).fetchone()
        if not row: abort(404)
        if row['status']!='pending': abort(409,description='Request was already reviewed')
        product_id=None
        if action=='approve':
            product_id=con.execute('SELECT COALESCE(MAX(id),0)+1 FROM products').fetchone()[0]
            data=dict(id=product_id,name=row['item_name'],category=row['category'],
                      price=row['suggested_price'],description=row['description'],
                      ingredients=row['description'],time=10,kcal=None,protein=None,
                      tags=[],allergens=['Check with staff'],diet=[],
                      image=row['image'] or '',available=False)
            con.execute('INSERT INTO products (id,data) VALUES (?,?)',(product_id,json.dumps(data)))
            # Approval creates a draft unavailable product; Manager must publish deliberately.
            con.execute('INSERT INTO menu_state (item_id,available,price) VALUES (?,?,?)',
                        (product_id,0,row['suggested_price']))
        new_status='approved' if action=='approve' else 'rejected'
        con.execute("""UPDATE product_requests SET status=?,manager_note=?,reviewed_at=?,
            reviewed_by=?,product_id=? WHERE id=? AND status='pending'""",
            (new_status,note,datetime.utcnow().isoformat(timespec='seconds'),g.staff['id'],product_id,request_id))
        audit('product_request_review',f'{request_id}: {new_status}')
        flash('Request '+new_status+'. Approved items start unavailable until published.','success')
        return redirect('/manager#product-requests')

    @app.post('/manager/product/<int:item_id>/publish')
    @staff_required('manager')
    def ops_publish_product(item_id):
        con=db()
        row=con.execute('SELECT id FROM products WHERE id=?',(item_id,)).fetchone()
        if not row: abort(404)
        stock=con.execute('SELECT quantity FROM inventory WHERE item_id=?',(item_id,)).fetchone()
        if stock is not None and stock['quantity']==0:
            abort(409,description='Cannot publish an item with zero tracked inventory.')
        con.execute('UPDATE menu_state SET available=1 WHERE item_id=?',(item_id,))
        audit('product_publish',f'item {item_id}')
        flash('Product is now available in the student menu.','success')
        return redirect('/manager#menu-admin')

    @app.get('/manager/analytics')
    @staff_required('manager')
    def ops_analytics():
        data=analytics_numbers(db())
        # HTML is separate from the student homepage and avoids a new template dependency.
        return render_template_string("""<!doctype html><html lang="en"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <title>AUT Dining · Manager Analytics</title><style>
        body{font:16px system-ui;background:#f8f5f2;color:#24342f;margin:0;padding:25px}
        main{max-width:1100px;margin:auto}h1{color:#800638}a{color:#800638}
        .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:12px}
        .card{background:#fff;border:1px solid #e2ded9;border-radius:15px;padding:20px}
        .card strong{display:block;font-size:29px;color:#073936;margin-top:6px}
        table{border-collapse:collapse;width:100%;background:white}td,th{padding:12px;border-bottom:1px solid #eee;text-align:left}
        </style><main><a href="/manager#analytics">← Manager workspace</a>
        <h1>Manager Analytics</h1><p>Demo operational metrics, not bank-verified revenue.</p>
        <div class="cards"><div class="card">All orders<strong>{{ a.total_orders }}</strong></div>
        <div class="card">Today's orders (UTC)<strong>{{ a.today_orders }}</strong></div>
        <div class="card">Active orders<strong>{{ a.active_orders }}</strong></div>
        <div class="card">Completed pickups<strong>{{ a.completed }}</strong></div>
        <div class="card">Demo paid value (UZS)<strong>{{ "{:,}".format(a.demo_paid_total) }}</strong></div>
        <div class="card">Low stock items<strong>{{ a.low_stock }}</strong></div>
        <div class="card">Average prep time<strong>{{ a.average_preparation_minutes if a.average_preparation_minutes is not none else '—' }} min</strong><small>{{a.preparation_samples}} samples</small></div></div>
        <h2>Popular items (all non-cancelled orders)</h2><table><tr><th>Item</th><th>Units ordered</th></tr>{% for p in a.popular %}<tr><td>{{p.name}}</td><td>{{p.qty}}</td></tr>{% else %}<tr><td colspan="2">No orders yet</td></tr>{% endfor %}</table>
        <h2>Daily order counts</h2><table><tr><th>Day (UTC)</th><th>Orders</th></tr>{% for d,n in a.daily %}<tr><td>{{d}}</td><td>{{n}}</td></tr>{% endfor %}</table></main></html>""",a=data)
