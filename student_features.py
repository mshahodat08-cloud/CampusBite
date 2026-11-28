"""Student convenience endpoints; all order lookups are owner-scoped.

No real payment, SMS, push notifications or background tasks. QR passes a
short-lived, signed pickup token to the existing Staff verification workflow.
"""
import io
import json
from datetime import datetime, timedelta
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from flask import request, session, jsonify, abort, Response, g, redirect, flash

QR_TTL_SECONDS = 600


def pickup_serializer(app):
    return URLSafeTimedSerializer(app.secret_key, salt="campusbite-pickup-v1")


def verify_signed_pickup(app, token, order):
    try:
        payload = pickup_serializer(app).loads(token, max_age=QR_TTL_SECONDS)
        return (isinstance(payload, dict)
                and payload.get("oid") == order["id"]
                and payload.get("sid") == order["student_id"]
                and payload.get("proof") == order["lookup_hash"][:20]
                and order["status"] == "Ready")
    except (BadSignature, SignatureExpired, TypeError, ValueError):
        return False


def init_student_features_db(con):
    con.execute("""CREATE TABLE IF NOT EXISTS student_pickup_reminders(
        order_id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL,
        created_at TEXT NOT NULL)""")
    con.execute("""CREATE TABLE IF NOT EXISTS order_help (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL,
        student_id INTEGER NOT NULL, message TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
        reply TEXT, created_at TEXT NOT NULL, replied_at TEXT, replied_by INTEGER)""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_order_help_student ON order_help(student_id,id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_order_help_status ON order_help(status,id)")
    con.commit()


def estimate_wait(con, order, menu):
    """Approximate only: menu preparation estimate plus earlier active queue."""
    try:
        items=json.loads(order["items_json"])
        catalog={m["id"]:m for m in menu}
        prep=max((int(catalog.get(int(i["id"]),{}).get("time") or 8)
                  for i in items),default=8)
    except (ValueError,TypeError,KeyError,AttributeError):
        prep=10
    ahead=con.execute("""SELECT COUNT(*) FROM orders WHERE id<? AND status IN
                         ('Received','Preparing')""",(order["id"],)).fetchone()[0]
    if order["status"] in ("Ready","Collected"): return [0,0]
    if order["status"]=="Preparing": return [max(1,prep//2),prep+3]
    lower=prep+min(ahead*2,20)
    return [lower,lower+6]


def maybe_create_reminders(con, sid, notify_student):
    """Called on authenticated polling; not a background scheduler."""
    now=datetime.utcnow()+timedelta(hours=5)
    rows=con.execute("""SELECT id,order_code,pickup_slot,status FROM orders
        WHERE student_id=? AND status IN ('Received','Preparing','Ready')
        AND id NOT IN (SELECT order_id FROM student_pickup_reminders WHERE student_id=?)""",
        (sid,sid)).fetchall()
    for order in rows:
        try:
            day=order["pickup_slot"][:10]
            clock=order["pickup_slot"][11:16]
            slot_at=datetime.fromisoformat(day+"T"+clock)
            minutes=(slot_at-now).total_seconds()/60
        except (ValueError,TypeError):
            continue
        if 0<=minutes<=20:
            con.execute('INSERT OR IGNORE INTO student_pickup_reminders VALUES (?,?,?)',
                        (order["id"],sid,datetime.utcnow().isoformat(timespec="seconds")))
            notify_student(con,sid,"reminder","Pickup time approaching",
                f"{order['order_code']} · Pickup slot starts at {clock}. Check your order status before visiting.")
    con.commit()


def register_student_features(app, db, staff_required, audit, menu_for_view, notify_student):
    def my_order(order_id):
        sid=session.get("student_id")
        if not sid or session.get("staff_id"): abort(403)
        order=db().execute('SELECT * FROM orders WHERE id=? AND student_id=?',
                           (order_id,sid)).fetchone()
        if not order: abort(404)
        return order

    @app.get("/api/student/orders")
    def student_live_orders():
        sid=session.get("student_id")
        if not sid or session.get("staff_id"): return jsonify(error="Student login required."),401
        con=db()
        maybe_create_reminders(con,sid,notify_student)
        rows=con.execute('SELECT * FROM orders WHERE student_id=? ORDER BY id DESC LIMIT 40',(sid,)).fetchall()
        out=[]
        catalog=menu_for_view()
        for o in rows:
            out.append(dict(id=o["id"],order_code=o["order_code"],status=o["status"],
                pickup_slot=o["pickup_slot"],payment_state=o["payment_state"],
                estimate_minutes=estimate_wait(con,o,catalog),
                created_at=o["created_at"]))
        response=jsonify(orders=out,estimate_note="Approximate kitchen estimate, not a guaranteed pickup time.")
        response.headers["Cache-Control"]="no-store"
        return response

    @app.get("/api/student/orders/<int:order_id>/reorder")
    def student_reorder(order_id):
        order=my_order(order_id)
        catalog={i["id"]:i for i in menu_for_view()}
        requested=json.loads(order["items_json"])
        added=[]; skipped=[]
        for item in requested:
            item_id=int(item["id"])
            current=catalog.get(item_id)
            if not current or not current["available"]:
                skipped.append(item.get("name","Meal"))
                continue
            stock=db().execute('SELECT quantity FROM inventory WHERE item_id=?',(item_id,)).fetchone()
            qty=min(8,int(item["qty"]),stock["quantity"] if stock else 8)
            if qty<=0:
                skipped.append(item.get("name","Meal"))
                continue
            added.append(dict(id=item_id,qty=qty,price=current["price"],name=current["name"]))
        return jsonify(items=added,skipped=skipped,notice="Prices, quantities and availability are refreshed. Review cart before checkout.")

    @app.get("/api/student/orders/<int:order_id>/qr")
    def student_pickup_qr(order_id):
        order=my_order(order_id)
        if order["status"]!="Ready" or order["payment_state"] not in ("demo_paid","paid","credit_approved"):
            return jsonify(error="Pickup QR becomes available when Ready and payment is confirmed."),409
        token=pickup_serializer(app).dumps({
            "oid":order["id"],"sid":order["student_id"],"proof":order["lookup_hash"][:20]})
        try:
            import qrcode
            from qrcode.image.svg import SvgPathImage
        except ImportError:
            return jsonify(error="QR renderer unavailable. Install requirements."),503
        # Scanner can type/paste this token in Staff's existing pickup_code field.
        qr=qrcode.make(token,image_factory=SvgPathImage,box_size=7,border=3)
        buf=io.BytesIO()
        qr.save(buf)
        response=Response(buf.getvalue(),mimetype="image/svg+xml")
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response

    @app.post("/student/orders/<int:order_id>/help")
    def student_order_help(order_id):
        order=my_order(order_id)
        message=request.form.get("message","").strip()
        if not 5<=len(message)<=1000: abort(400,description="Please describe the issue (5–1000 characters).")
        con=db()
        con.execute("""INSERT INTO order_help(order_id,student_id,message,created_at)
                       VALUES (?,?,?,?)""",(order_id,order["student_id"],message,
                       datetime.utcnow().isoformat(timespec="seconds")))
        con.commit()
        flash("Help request sent to kitchen support.","success")
        return redirect("/account#help",code=303)

    @app.get("/staff/api/order-help")
    @staff_required("staff","manager")
    def staff_order_help_list():
        rows=db().execute("""SELECT h.id,h.message,h.status,h.reply,h.created_at,
                      o.order_code FROM order_help h JOIN orders o ON o.id=h.order_id
                      ORDER BY h.id DESC LIMIT 100""").fetchall()
        return jsonify(tickets=[dict(x) for x in rows])

    @app.post("/staff/order-help/<int:ticket_id>/reply")
    @staff_required("staff")
    def staff_order_help_reply(ticket_id):
        reply=request.form.get("reply","").strip()
        if not 2<=len(reply)<=1000: abort(400)
        con=db()
        row=con.execute('SELECT id,student_id,order_id,status FROM order_help WHERE id=?',
                        (ticket_id,)).fetchone()
        if not row: abort(404)
        if row["status"]!="open": abort(409)
        con.execute("""UPDATE order_help SET status='answered',reply=?,replied_at=?,replied_by=?
                       WHERE id=? AND status='open'""",
                    (reply,datetime.utcnow().isoformat(timespec="seconds"),g.staff["id"],ticket_id))
        code=con.execute('SELECT order_code FROM orders WHERE id=?',(row["order_id"],)).fetchone()["order_code"]
        notify_student(con,row["student_id"],"help","Kitchen replied to your request",f"{code} · {reply}")
        audit("order_help_reply",f"ticket {ticket_id}; order {code}")
        flash("Reply sent to student.","success")
        return redirect("/staff#order-help",code=303)
