"""AUT student account integration tests (run when Flask is installed)."""
import pytest
pytest.importorskip('flask')
from test_web_integration import project, token

SAMPLE = {'mode':'register', 'username':'autstudent01', 'university_id':'AUT-2026-0001',
          'first_name':'Laylo', 'last_name':'Karimova', 'faculty':'School of Computing',
          'section':'SE-01', 'study_year':'2', 'phone':'+998901234567', 'email':'laylo@example.edu',
          'password':'strong-test-demo-password', 'confirm_password':'strong-test-demo-password'}

def submit(client, **overrides):
    data = dict(SAMPLE,csrf_token=token(client))
    data.update(overrides)
    return client.post('/student/auth',data=data)

def test_register_store_student_data(project):
    module, client = project
    r=submit(client)
    assert r.status_code==303 and r.location.endswith('/account')
    with module.app.app_context():
        row=module.db().execute('SELECT * FROM students WHERE username=?',('autstudent01',)).fetchone()
        assert row['university_id']=='AUT-2026-0001'
        assert row['first_name']=='Laylo' and row['last_name']=='Karimova'
        assert row['faculty']=='School of Computing' and row['section']=='SE-01'
        assert row['study_year']==2 and row['password_hash']!=SAMPLE['password']

def test_duplicate_student_id_and_bad_form_rejected(project):
    module,client=project
    submit(client)
    csrf=token(client)
    client.post('/student/logout',data={'csrf_token':csrf})
    r=submit(client,username='autstudent02')
    assert r.status_code==303 and 'mode=register' in r.location
    with module.app.app_context():
        assert module.db().execute('SELECT COUNT(*) FROM students').fetchone()[0]==1

def test_login_with_username_or_id_logout(project):
    module,client=project
    submit(client)
    for identity in ('autstudent01','AUT-2026-0001'):
        csrf=token(client)
        client.post('/student/logout',data={'csrf_token':csrf})
        r=client.post('/student/auth',data={'csrf_token':token(client),'mode':'login',
                 'username':identity,'password':SAMPLE['password']})
        assert r.status_code==303 and r.location.endswith('/account')
        assert client.get('/account').status_code==200
    client.post('/student/logout',data={'csrf_token':token(client)})
    assert client.get('/account').status_code in (302,303)

def test_password_mismatch_and_csrf_blocked(project):
    module,client=project
    assert client.post('/student/auth',data=SAMPLE).status_code==400
    r=submit(client,confirm_password='wrong-password-123')
    assert 'mode=register' in r.location
    with module.app.app_context():
        assert module.db().execute('SELECT COUNT(*) FROM students').fetchone()[0]==0
