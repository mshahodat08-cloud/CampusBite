"""Regressions for AUT operations: order alerts, stock, preparation, analytics, requests."""
import json
from datetime import timedelta
import pytest
pytest.importorskip('flask')
from werkzeug.security import generate_password_hash
from test_web_integration import project, token


def signin(module, client, role, username):
    password='example-qa-passphrase-123'
    with module.app.app_context():
        con=module.db()
        con.execute('INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)',
                    (username,generate_password_hash(password),role))
        con.commit()
    res=client.post('/'+role+'/login',data={'csrf_token':token(client),'username':username,'password':password})
    assert res.status_code in (302,303)
    return token(client)


def student_session(module, client):
    r=client.post('/student/auth',data={
        'csrf_token':token(client),'username':'testkitchenstudent',
        'password':'long-student-password-123','mode':'register',
        'university_id':'AUT-QA-KITCHEN-0001','first_name':'QA','last_name':'Student',
        'faculty':'School of Computing','section':'SE-01','phone':'+998901234567',
        'study_year':'2','confirm_password':'long-student-password-123'})
    assert r.status_code in (302,303)
    return token(client)


def test_operations_permissions(project):
    module,guest=project
    assert guest.get('/staff/api/order-alerts').status_code in (302,303)
    assert guest.get('/manager/analytics').status_code in (302,303)
    assert guest.post('/staff/product-request',data={'csrf_token':token(guest)}).status_code in (302,303)
    staff=module.app.test_client()
    csrf=signin(module,staff,'staff','qa_ops_staff_perm')
    assert staff.get('/staff/api/order-alerts').status_code==200
    assert staff.get('/staff/api/preparation').status_code==200
    assert staff.get('/manager/analytics').status_code==403
    assert staff.post('/manager/product-request/1/review',data={'csrf_token':csrf,'action':'approve'}).status_code==403
    manager=module.app.test_client()
    token_manager=signin(module,manager,'manager','qa_ops_manager_perm')
    assert manager.get('/manager/analytics').status_code==200
    assert manager.get('/staff/api/order-alerts').status_code==403
    assert manager.post('/staff/inventory/1',data={'csrf_token':token_manager,'quantity':'5','low_threshold':'2'}).status_code==403
    assert manager.post('/staff/product-request',data={'csrf_token':token_manager,'name':'Test'}).status_code==403


def test_inventory_reserves_units_and_rejects_stockout(project):
    module,student=project
    staff=module.app.test_client()
    csrf_staff=signin(module,staff,'staff','qa_ops_staff_stock')
    r=staff.post('/staff/inventory/1',data={'csrf_token':csrf_staff,'quantity':'2','low_threshold':'1'})
    assert r.status_code in (302,303)
    assert r.location.endswith('/staff#inventory')
    csrf_student=student_session(module,student)
    slot=module.valid_slots((module.today()+timedelta(days=1)).isoformat())[0]
    def order():
        return student.post('/api/orders',json={'items':[{'id':1,'qty':2}],
                             'slot':slot,'payment':'counter'},headers={'X-CSRF-Token':csrf_student})
    first=order()
    assert first.status_code==201,first.get_data(as_text=True)
    with module.app.app_context():
        con=module.db()
        inv=con.execute('SELECT quantity FROM inventory WHERE item_id=1').fetchone()
        assert inv['quantity']==0
        assert con.execute('SELECT available FROM menu_state WHERE item_id=1').fetchone()[0]==0
    repeat=order()
    assert repeat.status_code==409
    # Staff cannot show a zero-stock product as available.
    blocked=staff.post('/staff/menu/1',data={'csrf_token':csrf_staff,'available':'1'})
    assert blocked.status_code==409
    assert staff.get('/staff/api/inventory').get_json()['items'][0]['quantity']==0


def test_cancel_restocks_tracked_inventory(project):
    module,student=project
    staff=module.app.test_client()
    csrf_staff=signin(module,staff,'staff','qa_ops_staff_cancel')
    staff.post('/staff/inventory/1',data={'csrf_token':csrf_staff,'quantity':'4','low_threshold':'1'})
    csrf_student=student_session(module,student)
    slot=module.valid_slots((module.today()+timedelta(days=1)).isoformat())[0]
    result=student.post('/api/orders',json={'items':[{'id':1,'qty':1}],
                        'slot':slot,'payment':'counter'},headers={'X-CSRF-Token':csrf_student})
    assert result.status_code==201
    with module.app.app_context():
        con=module.db()
        oid=con.execute('SELECT id FROM orders WHERE order_code=?',
                        (result.get_json()['order_code'],)).fetchone()['id']
    cancelled=student.post(f'/account/orders/{oid}/cancel',data={'csrf_token':csrf_student})
    assert cancelled.status_code==303
    with module.app.app_context():
        con=module.db()
        assert con.execute('SELECT quantity FROM inventory WHERE item_id=1').fetchone()[0]==4


def test_staff_request_requires_manager_approval_then_manual_publish(project):
    module,_=project
    staff=module.app.test_client()
    manager=module.app.test_client()
    cs=signin(module,staff,'staff','qa_ops_staff_suggest')
    cm=signin(module,manager,'manager','qa_ops_manager_approve')
    res=staff.post('/staff/product-request',data={'csrf_token':cs,'name':'Autumn Soup',
        'category':'Main courses','suggested_price':'18000','description':'Pumpkin soup',
        'image':'/static/images/plov.webp'})
    assert res.status_code in (302,303)
    with module.app.app_context():
        con=module.db()
        rid=con.execute('SELECT MAX(id) FROM product_requests').fetchone()[0]
        assert con.execute('SELECT status FROM product_requests WHERE id=?',(rid,)).fetchone()[0]=='pending'
    approve=manager.post(f'/manager/product-request/{rid}/review',data={
        'csrf_token':cm,'action':'approve','note':'Approved draft'})
    assert approve.status_code in (302,303)
    with module.app.app_context():
        con=module.db()
        request_row=con.execute('SELECT status,product_id FROM product_requests WHERE id=?',(rid,)).fetchone()
        assert request_row['status']=='approved'
        new_id=request_row['product_id']
        assert con.execute('SELECT available FROM menu_state WHERE item_id=?',(new_id,)).fetchone()[0]==0
    duplicate=manager.post(f'/manager/product-request/{rid}/review',data={
        'csrf_token':cm,'action':'approve'})
    assert duplicate.status_code==409
    assert staff.post(f'/manager/product/{new_id}/publish',data={'csrf_token':cs}).status_code==403
    published=manager.post(f'/manager/product/{new_id}/publish',data={'csrf_token':cm})
    assert published.status_code in (302,303)
    with module.app.app_context():
        assert module.db().execute('SELECT available FROM menu_state WHERE item_id=?',(new_id,)).fetchone()[0]==1


def test_analytics_counts_and_timer_status(project):
    module,student=project
    manager=module.app.test_client()
    staff=module.app.test_client()
    cm=signin(module,manager,'manager','qa_ops_manager_analytics')
    cs=signin(module,staff,'staff','qa_ops_staff_timer')
    initial=manager.get('/manager/analytics')
    assert initial.status_code==200
    assert b'Manager Analytics' in initial.data
    token_student=student_session(module,student)
    slot=module.valid_slots((module.today()+timedelta(days=1)).isoformat())[0]
    created=student.post('/api/orders',json={'items':[{'id':1,'qty':1}],
                      'slot':slot,'payment':'test'},headers={'X-CSRF-Token':token_student})
    assert created.status_code==201
    code=created.get_json()['order_code']
    alerts=staff.get('/staff/api/order-alerts?after=0').get_json()
    assert any(o['order_code']==code for o in alerts['orders'])
    with module.app.app_context():
        oid=module.db().execute('SELECT id FROM orders WHERE order_code=?',(code,)).fetchone()[0]
    change=staff.post(f'/staff/order/{oid}/status',data={'csrf_token':cs,'status':'Preparing'})
    assert change.status_code in (302,303)
    timers=staff.get('/staff/api/preparation').get_json()['orders']
    assert any(r['code']==code and r['status']=='Preparing' and r['elapsed_minutes'] is not None for r in timers)
    with module.app.app_context():
        from operations_features import analytics_numbers
        summary=analytics_numbers(module.db())
        assert summary['total_orders']==1
        assert summary['active_orders']==1
        assert summary['demo_paid_total']==28000
