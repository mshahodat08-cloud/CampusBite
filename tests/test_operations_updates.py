"""Manager and Staff update regression tests for the AUT operations dashboard."""
import json
import pytest
pytest.importorskip("flask")
from werkzeug.security import generate_password_hash
from test_web_integration import project, token


def login_as(module, client, role, username):
    password = "strong-test-staff-password"
    with module.app.app_context():
        con = module.db()
        con.execute("INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)",
                    (username,generate_password_hash(password),role))
        con.commit()
    result = client.post(f"/{role}/login", data={
        "csrf_token":token(client), "username":username, "password":password})
    assert result.status_code in (302,303)
    return token(client)


def test_manager_can_create_category_and_edit_product_without_disabling_it(project):
    module, _ = project
    manager = module.app.test_client()
    csrf = login_as(module, manager, "manager", "qa_manager_ops")
    assert manager.get("/manager").status_code == 200
    created = manager.post("/manager/category", data={
        "csrf_token":csrf, "name":"Campus Specials"})
    assert created.status_code == 302
    assert created.location.endswith("/manager#menu-admin")
    with module.app.app_context():
        con = module.db()
        assert con.execute("SELECT 1 FROM categories WHERE name='Campus Specials'").fetchone()
        before = con.execute("SELECT available FROM menu_state WHERE item_id=1").fetchone()[0]
    updated = manager.post("/manager/product/1", data={
        "csrf_token":csrf, "name":"Uzbek Plov", "category":"Campus Specials",
        "price":"33000", "time":"12", "image":"/static/images/plov.webp",
        "description":"Updated demo description", "ingredients":"Rice, carrots",
        "allergens":"", "kcal":"600", "protein":"20"})
    assert updated.status_code == 302
    assert updated.location.endswith("/manager#menu-admin")
    with module.app.app_context():
        con=module.db()
        row=con.execute("SELECT price,available FROM menu_state WHERE item_id=1").fetchone()
        assert row["price"]==33000 and row["available"]==before
        product=json.loads(con.execute("SELECT data FROM products WHERE id=1").fetchone()[0])
        assert product["category"]=="Campus Specials"
        assert product["image"]=="/static/images/plov.webp"


def test_staff_can_toggle_availability_but_cannot_change_prices(project):
    module, _ = project
    staff = module.app.test_client()
    csrf = login_as(module, staff, "staff", "qa_staff_ops")
    assert staff.get("/staff").status_code==200
    response=staff.post("/staff/menu/1",data={"csrf_token":csrf})
    assert response.status_code==302
    assert response.location.endswith("/staff#menu-admin")
    with module.app.app_context():
        assert module.db().execute("SELECT available FROM menu_state WHERE item_id=1").fetchone()[0]==0
    response=staff.post("/staff/menu/1",data={"csrf_token":csrf,"available":"1"})
    assert response.status_code==302
    with module.app.app_context():
        assert module.db().execute("SELECT available FROM menu_state WHERE item_id=1").fetchone()[0]==1
    denied=staff.post("/manager/product/1",data={"csrf_token":csrf,"price":"1000"})
    assert denied.status_code==403


def test_manager_cannot_change_stock_or_order_status(project):
    module,_=project
    manager=module.app.test_client()
    csrf=login_as(module,manager,"manager","qa_manager_guard")
    assert manager.post("/staff/menu/1",data={"csrf_token":csrf}).status_code==403
    assert manager.post("/staff/order/1/status",data={
        "csrf_token":csrf,"status":"Preparing"}).status_code==403


def test_product_validation_rejects_bad_price(project):
    module,_=project
    manager=module.app.test_client()
    csrf=login_as(module,manager,"manager","qa_manager_validation")
    bad=manager.post("/manager/product/1",data={
        "csrf_token":csrf,"name":"Plov","category":"Main courses",
        "price":"0","time":"12"})
    assert bad.status_code==400
    with module.app.app_context():
        assert module.db().execute("SELECT price FROM menu_state WHERE item_id=1").fetchone()[0]==28000
