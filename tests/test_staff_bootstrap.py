"""Bootstrap demo Staff and Manager accounts with independent credentials."""
import pytest
pytest.importorskip("flask")
from werkzeug.security import check_password_hash
from test_web_integration import project,token


def test_separate_staff_bootstrap_accounts(project,monkeypatch):
    module,_=project
    monkeypatch.setenv("STAFF_USERNAME","aut_manager_demo")
    monkeypatch.setenv("STAFF_PASSWORD","unique-manager-demo-password")
    monkeypatch.setenv("KITCHEN_STAFF_USERNAME","aut_kitchen_demo")
    monkeypatch.setenv("KITCHEN_STAFF_PASSWORD","unique-kitchen-demo-password")
    module.init_db()
    module.init_db()
    with module.app.app_context():
        con=module.db()
        rows=con.execute("SELECT username,password_hash,role FROM staff WHERE username IN (?,?)",
            ("aut_manager_demo","aut_kitchen_demo")).fetchall()
        assert len(rows)==2
        assert {r["username"]:r["role"] for r in rows}=={
            "aut_manager_demo":"manager","aut_kitchen_demo":"staff"}
        assert check_password_hash(next(r for r in rows if r["role"]=="staff")["password_hash"],
                                   "unique-kitchen-demo-password")
    staff=module.app.test_client()
    manager=module.app.test_client()
    assert staff.post("/staff/login",data={"csrf_token":token(staff),
      "username":"aut_kitchen_demo","password":"unique-kitchen-demo-password"}).status_code==302
    assert staff.get("/staff").status_code==200
    assert staff.get("/manager").status_code==403
    assert manager.post("/manager/login",data={"csrf_token":token(manager),
      "username":"aut_manager_demo","password":"unique-manager-demo-password"}).status_code==302
    assert manager.get("/manager").status_code==200
    assert manager.get("/staff").status_code==403


def test_staff_role_name_conflict_is_rejected(project,monkeypatch):
    module,_=project
    monkeypatch.setenv("STAFF_USERNAME","same_username")
    monkeypatch.setenv("STAFF_PASSWORD","unique-manager-demo-password")
    monkeypatch.setenv("KITCHEN_STAFF_USERNAME","same_username")
    monkeypatch.setenv("KITCHEN_STAFF_PASSWORD","unique-kitchen-demo-password")
    with pytest.raises(RuntimeError,match="must be different"):
        module.init_db()
