"""Security regression checks, run with pytest after pip install -r requirements.txt."""
import pytest
pytest.importorskip('flask')
from test_web_integration import project,token
from werkzeug.security import generate_password_hash

def test_guest_cannot_order(project):
    module,client=project
    csrf=token(client)
    res=client.post('/api/orders',json={'name':'Guest','items':[{'id':1,'qty':1}],'slot':'2026-12-01 12:00–12:10','payment':'test'},headers={'X-CSRF-Token':csrf})
    assert res.status_code==401
    assert b'sign in' in res.data.lower()

def test_staff_and_manager_credentials_are_not_interchangeable(project):
    module,client=project
    with module.app.app_context():
        con=module.db()
        con.execute("INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)",('staff01',generate_password_hash('staff-secret-password'),'staff'))
        con.execute("INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)",('manager01',generate_password_hash('manager-secret-password'),'manager'))
        con.commit()
    csrf=token(client)
    wrong=client.post('/manager/login',data={'csrf_token':csrf,'username':'staff01','password':'staff-secret-password'})
    assert wrong.status_code==303
    with client.session_transaction() as sess: assert 'staff_id' not in sess
    res=client.post('/staff/login',data={'csrf_token':csrf,'username':'staff01','password':'staff-secret-password'})
    assert res.status_code in (302,303)
    assert client.get('/manager').status_code==403
    assert client.get('/staff').status_code==200
    csrf=token(client)
    client.post('/staff/logout',data={'csrf_token':csrf})
    csrf=token(client)
    res=client.post('/manager/login',data={'csrf_token':csrf,'username':'manager01','password':'manager-secret-password'})
    assert res.status_code in (302,303)
    assert client.get('/manager').status_code==200
    assert client.get('/staff').status_code==403

def test_wishlist_notification_persists_in_database(project):
    module,client=project
    csrf=token(client)
    res=client.post('/student/auth',data={'csrf_token':csrf,'username':'studentnotice','password':'a-long-test-passphrase','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'a-long-test-passphrase'})
    assert res.status_code in (301,302,303)
    csrf=token(client)
    r=client.post('/favourite/1',headers={'X-CSRF-Token':csrf,'Accept':'application/json'})
    assert r.status_code==200 and r.json['saved'] is True
    messages=client.get('/api/notifications').json['notifications']
    assert any(n['kind']=='favourite' for n in messages)
    read=client.post('/api/notifications/read',headers={'X-CSRF-Token':csrf})
    assert read.status_code==200
    assert all(n['read'] for n in client.get('/api/notifications').json['notifications'])

def test_manager_cannot_change_kitchen_order_status(project):
    module,client=project
    with module.app.app_context():
        con=module.db()
        con.execute("INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)",('boss',generate_password_hash('manager-secret-password'),'manager'))
        con.commit()
    csrf=token(client)
    client.post('/manager/login',data={'csrf_token':csrf,'username':'boss','password':'manager-secret-password'})
    csrf=token(client)
    assert client.post('/staff/order/1/status',data={'csrf_token':csrf,'status':'Preparing'}).status_code==403


def test_staff_cannot_change_manager_prices(project):
    module,client=project
    with module.app.app_context():
        con=module.db()
        con.execute("INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)",('cook',generate_password_hash('staff-secret-password'),'staff'))
        con.commit()
    csrf=token(client)
    client.post('/staff/login',data={'csrf_token':csrf,'username':'cook','password':'staff-secret-password'})
    csrf=token(client)
    assert client.post('/manager/product/1',data={'csrf_token':csrf,'price':'999999'}).status_code==403
