"""Student convenience, permissions, QR, reminder and support regressions."""
from datetime import datetime,timedelta
import json
import pytest
pytest.importorskip('flask')
from werkzeug.security import generate_password_hash
from test_web_integration import project,token


def register(client,username,uni):
    pw='student-test-password-123'
    r=client.post('/student/auth',data={'csrf_token':token(client),'mode':'register',
       'username':username,'university_id':uni,'first_name':'QA','last_name':'Student',
       'faculty':'School of Computing','section':'SE-01','phone':'+998901234567',
       'study_year':'2','password':pw,'confirm_password':pw})
    assert r.status_code in (302,303)
    return token(client)


def staff_login(module,client,role='staff'):
    username='qa_'+role+'_studentfeature'
    password='test-staff-password-123'
    with module.app.app_context():
        con=module.db()
        con.execute('INSERT INTO staff(username,password_hash,role) VALUES(?,?,?)',
                    (username,generate_password_hash(password),role))
        con.commit()
    r=client.post('/'+role+'/login',data={'csrf_token':token(client),'username':username,'password':password})
    assert r.status_code in (302,303)
    return token(client)


def order_for(module,client,csrf,payment='test'):
    slot=module.valid_slots((module.today()+timedelta(days=1)).isoformat())[0]
    r=client.post('/api/orders',json={'items':[{'id':1,'qty':2}], 'slot':slot,'payment':payment},
      headers={'X-CSRF-Token':csrf})
    assert r.status_code==201,r.get_data(as_text=True)
    with module.app.app_context():
        row=module.db().execute('SELECT * FROM orders WHERE order_code=?',
                               (r.get_json()['order_code'],)).fetchone()
        return dict(row),r.get_json()


def test_student_reorder_current_price_and_owner_guard(project):
    module,student=project
    csrf=register(student,'reorderstudent','AUT-QA-R1')
    order,_=order_for(module,student,csrf)
    owner=student.get('/api/student/orders/'+str(order['id'])+'/reorder')
    assert owner.status_code==200
    assert owner.get_json()['items'][0]['qty']==2
    with module.app.app_context():
        con=module.db()
        con.execute('UPDATE menu_state SET price=31000 WHERE item_id=1')
        con.commit()
    assert student.get('/api/student/orders/'+str(order['id'])+'/reorder').get_json()['items'][0]['price']==31000
    other=module.app.test_client()
    register(other,'anotherstudent','AUT-QA-R2')
    assert other.get('/api/student/orders/'+str(order['id'])+'/reorder').status_code==404
    assert other.get('/api/student/orders/'+str(order['id'])+'/qr').status_code==404
    assert other.post('/student/orders/'+str(order['id'])+'/help',
                     data={'csrf_token':token(other),'message':'Please help me'}).status_code==404
    with module.app.app_context():
        con=module.db()
        con.execute('UPDATE menu_state SET available=0 WHERE item_id=1')
        con.commit()
    result=student.get('/api/student/orders/'+str(order['id'])+'/reorder').get_json()
    assert result['items']==[] and result['skipped']


def test_estimated_wait_and_live_order_access(project):
    module,student=project
    assert student.get('/api/student/orders').status_code==401
    csrf=register(student,'livewaitstudent','AUT-QA-LIVE')
    order,_=order_for(module,student,csrf)
    r=student.get('/api/student/orders')
    assert r.status_code==200
    row=r.get_json()['orders'][0]
    assert row['id']==order['id']
    assert row['status']=='Received'
    assert len(row['estimate_minutes'])==2
    assert row['estimate_minutes'][0]>=0
    assert b'not a guaranteed' in r.data
    with module.app.app_context():
        con=module.db()
        con.execute('UPDATE orders SET status=? WHERE id=?',('Ready',order['id']))
        con.commit()
    assert student.get('/api/student/orders').get_json()['orders'][0]['estimate_minutes']==[0,0]


def test_pickup_qr_requires_ready_paid_owner_and_valid_signature(project):
    module,student=project
    csrf=register(student,'qrstudent','AUT-QA-QR')
    order,_=order_for(module,student,csrf,payment='counter')
    url=f"/api/student/orders/{order['id']}/qr"
    assert student.get(url).status_code==409
    with module.app.app_context():
        con=module.db()
        con.execute("UPDATE orders SET status='Ready' WHERE id=?",(order['id'],))
        con.commit()
    assert student.get(url).status_code==409
    with module.app.app_context():
        con=module.db()
        con.execute("UPDATE orders SET payment_state='paid' WHERE id=?",(order['id'],))
        con.commit()
        from student_features import pickup_serializer, verify_signed_pickup
        signed=pickup_serializer(module.app).dumps(dict(
          oid=order['id'],sid=order['student_id'],proof=order['lookup_hash'][:20]))
        latest=con.execute('SELECT * FROM orders WHERE id=?',(order['id'],)).fetchone()
        assert verify_signed_pickup(module.app,signed,latest)
        assert not verify_signed_pickup(module.app,signed+'bad',latest)
        assert not verify_signed_pickup(module.app,pickup_serializer(module.app).dumps({
          'oid':order['id']+1,'sid':order['student_id'],'proof':order['lookup_hash'][:20]}),latest)
    qr=student.get(url)
    assert qr.status_code==200
    assert qr.mimetype=='image/svg+xml'
    assert b'<svg' in qr.data
    staff=module.app.test_client()
    cs=staff_login(module,staff)
    with module.app.app_context():
        con=module.db()
        con.execute("UPDATE orders SET status='Ready' WHERE id=?",(order['id'],))
        con.commit()
    pickup=staff.post('/staff/order/'+str(order['id'])+'/status',data={
         'csrf_token':cs,'status':'Collected','pickup_code':signed})
    assert pickup.status_code in (302,303)
    assert student.get(url).status_code==409


def test_reminder_generated_once_on_authenticated_poll(project):
    module,student=project
    csrf=register(student,'reminderstudent','AUT-QA-REM')
    order,_=order_for(module,student,csrf)
    local_now=datetime.utcnow()+timedelta(hours=5,minutes=10)
    slot=local_now.strftime('%Y-%m-%d %H:%M')+'–'+(local_now+timedelta(minutes=10)).strftime('%H:%M')
    with module.app.app_context():
        con=module.db()
        con.execute('UPDATE orders SET pickup_slot=? WHERE id=?',(slot,order['id']))
        con.commit()
    for _ in range(3): assert student.get('/api/student/orders').status_code==200
    with module.app.app_context():
        con=module.db()
        assert con.execute('SELECT COUNT(*) FROM student_pickup_reminders WHERE order_id=?',(order['id'],)).fetchone()[0]==1
        assert con.execute("SELECT COUNT(*) FROM student_notifications WHERE student_id=? AND kind='reminder'",
            (order['student_id'],)).fetchone()[0]==1


def test_help_request_staff_response_and_manager_permission(project):
    module,student=project
    csrf=register(student,'helpstudent','AUT-QA-HELP')
    order,_=order_for(module,student,csrf)
    url=f"/student/orders/{order['id']}/help"
    assert student.post(url,data={'csrf_token':csrf,'message':'x'}).status_code==400
    result=student.post(url,data={'csrf_token':csrf,'message':'My lunch is missing a drink.'})
    assert result.status_code==303
    with module.app.app_context():
        con=module.db()
        tid=con.execute('SELECT MAX(id) FROM order_help').fetchone()[0]
    staff=module.app.test_client()
    manager=module.app.test_client()
    cs=staff_login(module,staff)
    cm=staff_login(module,manager,'manager')
    assert manager.get('/staff/api/order-help').status_code==200
    assert manager.post(f'/staff/order-help/{tid}/reply',data={
      'csrf_token':cm,'reply':'Please visit the kitchen.'}).status_code==403
    assert staff.get('/staff/api/order-help').get_json()['tickets'][0]['order_code']==order['order_code']
    sent=staff.post(f'/staff/order-help/{tid}/reply',data={
      'csrf_token':cs,'reply':'Please collect the drink at the counter.'})
    assert sent.status_code==303
    assert staff.post(f'/staff/order-help/{tid}/reply',data={
      'csrf_token':cs,'reply':'Duplicate reply'}).status_code==409
    with module.app.app_context():
        con=module.db()
        row=con.execute('SELECT status,reply FROM order_help WHERE id=?',(tid,)).fetchone()
        assert row['status']=='answered'
        assert 'drink' in row['reply']
    assert b'drink' in student.get('/account').data
