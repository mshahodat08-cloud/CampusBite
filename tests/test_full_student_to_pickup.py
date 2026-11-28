"""Full student-to-pickup regression. Run on a PC with requirements installed.

This test uses a temporary SQLite database and TESTING app; it never charges money.
"""
import pytest
pytest.importorskip('flask')
from datetime import timedelta
from werkzeug.security import generate_password_hash
from test_web_integration import project, token


def signin_staff(client, role, username, password):
    csrf=token(client)
    res=client.post(f'/{role}/login',data={
        'username':username, 'password':password,'csrf_token':csrf
    })
    assert res.status_code in (302,303), f'{role} login failed: {res.status_code}'


def test_full_order_to_payment_to_pickup_and_notifications(project):
    module, student = project
    staff = module.app.test_client()
    manager = module.app.test_client()
    csrf=token(student)

    # Guest cannot order, even with a valid form and CSRF.
    import datetime
    day=(module.today()+timedelta(days=1)).isoformat()
    slot=module.valid_slots(day)[0]
    payload={'items':[{'id':1,'qty':2}], 'slot':slot,'payment':'counter','language':'uz'}
    denied=student.post('/api/orders',json=payload,headers={'X-CSRF-Token':csrf})
    assert denied.status_code==401

    # Student registration and authenticated order creation.
    registered=student.post('/student/auth',data={'csrf_token':csrf,'username':'pickupstudent','password':'very-strong-demo-password','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'very-strong-demo-password'})
    assert registered.status_code in (302,303)
    csrf=token(student)
    placed=student.post('/api/orders',json=payload,headers={'X-CSRF-Token':csrf})
    assert placed.status_code==201, placed.get_data(as_text=True)
    order=placed.get_json()
    assert order['total']==56000 and order['payment_state']=='pending'
    code,lookup=order['order_code'],order['lookup_code']
    # A malformed short lookup is rejected before checking order ownership.\n    assert student.get(f'/api/orders/{code}?lookup=wrong').status_code==400\n    # A well-formed but incorrect lookup must not disclose the order.\n    assert student.get(f'/api/orders/{code}?lookup=wrong-lookup-123').status_code==404
    tracked=student.get(f'/api/orders/{code}?lookup={lookup}').get_json()
    assert tracked['status']=='Received' and tracked['payment_state']=='pending'
    with module.app.app_context():
        con=module.db()
        oid=con.execute('SELECT id FROM orders WHERE order_code=?',(code,)).fetchone()['id']
        con.execute('INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)',('qa_staff',generate_password_hash('qa-staff-password-123'),'staff'))
        con.execute('INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)',('qa_manager',generate_password_hash('qa-manager-password-123'),'manager'))
        con.commit()

    # Manager cannot manage the kitchen's preparation statuses or counter payment.
    signin_staff(manager,'manager','qa_manager','qa-manager-password-123')
    csrf_manager=token(manager)
    assert manager.post(f'/staff/order/{oid}/status',data={'csrf_token':csrf_manager,'status':'Preparing'}).status_code==403
    assert manager.post(f'/staff/payment/{oid}',data={'csrf_token':csrf_manager,'action':'paid','reference':'counter-test'}).status_code==403

    # Staff moves order Received -> Preparing -> Ready.
    signin_staff(staff,'staff','qa_staff','qa-staff-password-123')
    csrf_staff=token(staff)
    # A real order with items must render in the staff dashboard without a 500.\n    assert staff.get('/staff').status_code==200\n    assert b'Plov' in staff.get('/staff').data
    assert staff.get('/manager').status_code==403
    for status in ('Preparing','Ready'):
        res=staff.post(f'/staff/order/{oid}/status',data={'csrf_token':csrf_staff,'status':status})
        assert res.status_code in (302,303), (status,res.status_code)
        assert student.get(f'/api/orders/{code}?lookup={lookup}').get_json()['status']==status

    # Cannot collect an unpaid meal or collect with an incorrect private code.
    no_payment=staff.post(f'/staff/order/{oid}/status',data={'csrf_token':csrf_staff,'status':'Collected','pickup_code':lookup})
    assert no_payment.status_code==400
    pay=staff.post(f'/staff/payment/{oid}',data={'csrf_token':csrf_staff,'action':'paid','reference':'COUNTER-QA-001'})
    assert pay.status_code in (302,303)
    wrong_code=staff.post(f'/staff/order/{oid}/status',data={'csrf_token':csrf_staff,'status':'Collected','pickup_code':'invalid-code'})
    assert wrong_code.status_code==400
    completed=staff.post(f'/staff/order/{oid}/status',data={'csrf_token':csrf_staff,'status':'Collected','pickup_code':lookup})
    assert completed.status_code in (302,303)
    final=student.get(f'/api/orders/{code}?lookup={lookup}').get_json()
    assert final['status']=='Collected' and final['payment_state']=='paid'
    notes=student.get('/api/notifications').get_json()['notifications']
    titles=[n['title'].lower() for n in notes]
    assert any('confirmed' in t for t in titles)
    assert any('prepar' in t for t in titles)
    assert any('ready' in t for t in titles)
    assert any('payment' in t for t in titles)
    assert any('collected' in t for t in titles)


def test_demo_payment_is_simulated_not_a_real_charge(project):
    module,student=project
    csrf=token(student)
    student.post('/student/auth',data={'csrf_token':csrf,'username':'demopayment','password':'very-strong-demo-password','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'very-strong-demo-password'})
    csrf=token(student)
    day=(module.today()+timedelta(days=1)).isoformat()
    order=student.post('/api/orders',json={'items':[{'id':1,'qty':1}], 'slot':module.valid_slots(day)[0], 'payment':'test'},headers={'X-CSRF-Token':csrf})
    assert order.status_code==201
    assert order.get_json()['payment_state']=='demo_paid'
