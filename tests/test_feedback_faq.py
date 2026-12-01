"""New feedback, FAQ and operations permission tests."""
from test_web_integration import project,token
from werkzeug.security import generate_password_hash


def test_faq_and_login_gate(project):
    _module,client=project
    home=client.get('/')
    assert b'Frequently asked questions' in home.data
    assert b'Your voice matters.' in home.data
    csrf=token(client)
    r=client.post('/feedback',data={'csrf_token':csrf,'rating':'5','kind':'suggestion','message':'Please serve more plov varieties.'})
    assert r.status_code==303
    assert '/student/auth?' in r.headers['Location']


def test_feedback_creates_student_notice_and_validates(project):
    module,client=project
    csrf=token(client)
    client.post('/student/auth',data={'csrf_token':csrf,'username':'suggestor','password':'a-long-test-passphrase','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'a-long-test-passphrase'})
    csrf=token(client)
    res=client.post('/feedback',data={'csrf_token':csrf,'rating':'5','kind':'suggestion','message':'Please serve more plov varieties.'})
    assert res.status_code==303
    assert res.headers['Location'].endswith('/?feedback=sent#feedback')
    with module.app.app_context():
        row=module.db().execute('SELECT kind,message,student_id FROM feedback').fetchone()
        assert row['kind']=='suggestion'
        assert row['student_id'] is not None
    assert any(n['kind']=='feedback' for n in client.get('/api/notifications').json['notifications'])
    bad=client.post('/feedback',data={'csrf_token':csrf,'rating':'7','kind':'issue','message':'Broken item'} )
    assert bad.status_code==400


def test_staff_cannot_reply_but_manager_can(project):
    module,client=project
    csrf=token(client)
    client.post('/student/auth',data={'csrf_token':csrf,'username':'testfeedback','password':'a-long-test-passphrase','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'a-long-test-passphrase'})
    csrf=token(client)
    client.post('/feedback',data={'csrf_token':csrf,'rating':'4','kind':'issue','message':'The lunch could be warmer.'})
    with module.app.app_context():
        feedback_id=module.db().execute('SELECT id FROM feedback').fetchone()[0]
        con=module.db()
        con.execute('INSERT INTO staff(username,password_hash,role) VALUES (?,?,?)',('replystaff',generate_password_hash('staff-long-password'),'staff'))
        con.execute('INSERT INTO staff(username,password_hash,role) VALUES (?,?,?)',('replymanager',generate_password_hash('manager-long-password'),'manager'))
        con.commit()
    csrf=token(client)
    client.post('/student/logout',data={'csrf_token':csrf})
    csrf=token(client)
    client.post('/staff/login',data={'csrf_token':csrf,'username':'replystaff','password':'staff-long-password'})
    csrf=token(client)
    res=client.post(f'/manager/feedback/{feedback_id}/reply',data={'csrf_token':csrf,'reply':'Thank you, we will check.'})
    assert res.status_code==403
    csrf=token(client)
    client.post('/staff/logout',data={'csrf_token':csrf})
    csrf=token(client)
    client.post('/manager/login',data={'csrf_token':csrf,'username':'replymanager','password':'manager-long-password'})
    csrf=token(client)
    response=client.post(f'/manager/feedback/{feedback_id}/reply',data={'csrf_token':csrf,'reply':'We will review food temperature with staff.'})
    assert response.status_code==303
    with module.app.app_context():
        row=module.db().execute('SELECT reply FROM feedback WHERE id=?',(feedback_id,)).fetchone()
        assert row['reply'].startswith('We will')
        notice=module.db().execute("SELECT kind FROM student_notifications WHERE kind='feedback_reply'").fetchone()
        assert notice
