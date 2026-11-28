"""Run after installing requirements: pytest -q tests/test_web_integration.py"""
import importlib.util
import sys
import pytest

pytest.importorskip('flask')

@pytest.fixture()
def project(tmp_path,monkeypatch):
    monkeypatch.setenv('DATABASE_PATH',str(tmp_path/'test.db'))
    monkeypatch.setenv('SECRET_KEY','test-suite-only-1234567890-unique')
    monkeypatch.delenv('STAFF_USERNAME',raising=False)
    monkeypatch.delenv('STAFF_PASSWORD',raising=False)
    path=str(__import__('pathlib').Path(__file__).resolve().parents[1]/'app.py')
    spec=importlib.util.spec_from_file_location('campusbite_test_app',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.config.update(TESTING=True)
    return module,module.app.test_client()

def token(client):
    client.get('/')
    with client.session_transaction() as session:
        return session['csrf_token']

def test_catalogue_and_health(project):
    module,client=project
    assert client.get('/health').status_code==200
    assert client.get('/').status_code==200
    with module.app.app_context():
        menu=module.menu_for_view()
        assert menu
        module.db().execute('UPDATE menu_state SET available=0 WHERE item_id=?',(menu[0]['id'],))
        module.db().commit()
        assert not next(x for x in module.menu_for_view() if x['id']==menu[0]['id'])['available']

def test_auth_and_profile(project):
    _module,client=project
    assert client.get('/account').status_code in (301,302,303)
    csrf=token(client)
    r=client.post('/student/auth',data={'csrf_token':csrf,'username':'testing_learner','password':'a-long-test-passphrase','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'a-long-test-passphrase'})
    assert r.status_code in (301,302,303)
    assert client.get('/account').status_code==200
    csrf=token(client)
    r=client.post('/account/profile',data={'csrf_token':csrf,'display_name':'Test Learner','bio':'Student','preferred_language':'uz','avatar_theme':'sage','notification_opt_in':'1'})
    assert r.status_code==303
    assert b'Test Learner' in client.get('/account').data
    assert client.get('/api/my-orders').status_code==200
    assert client.get('/manager/engineering').status_code in (301,302,303)

def test_csrf_rejection(project):
    _,client=project
    assert client.post('/feedback',data={'rating':'5','message':'Good'}).status_code==400


def test_student_cannot_cancel_others_order(project):
    module,client=project
    csrf=token(client)
    client.post('/student/auth',data={'csrf_token':csrf,'username':'student_one','password':'a-long-test-passphrase','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'a-long-test-passphrase'})
    with module.app.app_context():
        con=module.db()
        con.execute("INSERT INTO orders (order_code,lookup_hash,customer_name,pickup_slot,items_json,total,status,payment_mode,created_at,student_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ('CB-OTHER','hash','Other Student','2027-01-01 12:00–12:10','[]',1000,'Received','counter','2026-11-27T00:00:00',999))
        con.commit()
        oid=con.execute("SELECT id FROM orders WHERE order_code='CB-OTHER'").fetchone()[0]
    csrf=token(client)
    assert client.post(f'/account/orders/{oid}/cancel',data={'csrf_token':csrf}).status_code==404
    with module.app.app_context():
        assert module.db().execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()['status']=='Received'


def test_student_cancel_received_only(project):
    module,client=project
    csrf=token(client)
    client.post('/student/auth',data={'csrf_token':csrf,'username':'student_two','password':'a-long-test-passphrase','mode':'register','university_id':'AUT'+str(abs(hash('test'))%1000000),'first_name':'Test','last_name':'Student','faculty':'School of Computing','section':'SE-01','phone':'+998901234567','study_year':'2','confirm_password':'a-long-test-passphrase'})
    with client.session_transaction() as sess: sid=sess['student_id']
    with module.app.app_context():
        con=module.db()
        con.execute("INSERT INTO orders (order_code,lookup_hash,customer_name,pickup_slot,items_json,total,status,payment_mode,created_at,student_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ('CB-OWN','hash','Me','2027-01-01 12:00–12:10','[]',1000,'Received','counter','2026-11-27T00:00:00',sid))
        con.commit()
        oid=con.execute("SELECT id FROM orders WHERE order_code='CB-OWN'").fetchone()[0]
    csrf=token(client)
    assert client.post(f'/account/orders/{oid}/cancel',data={'csrf_token':csrf}).status_code==303
    with module.app.app_context():
        assert module.db().execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()['status']=='Cancelled'
    assert client.post(f'/account/orders/{oid}/cancel',data={'csrf_token':csrf}).status_code==409


def test_profile_renders_after_order_creation(project):
    """Regression: order item lists must not resolve dict.items on the Jinja template."""
    module, client = project
    csrf = token(client)
    response = client.post('/student/auth', data={
        'csrf_token': csrf, 'username': 'profile_orders_student',
        'password': 'a-long-test-passphrase', 'mode': 'register',
        'university_id': 'AUT-QA-2026-001', 'first_name': 'Test',
        'last_name': 'Student', 'faculty': 'School of Computing',
        'section': 'SE-01', 'phone': '+998901234567',
        'study_year': '2', 'confirm_password': 'a-long-test-passphrase'
    })
    assert response.status_code == 303
    with client.session_transaction() as sess:
        sid = sess['student_id']
    with module.app.app_context():
        con = module.db()
        con.execute(
            'INSERT INTO orders (order_code,lookup_hash,customer_name,pickup_slot,'
            'items_json,total,status,payment_mode,created_at,student_id) '
            'VALUES (?,?,?,?,?,?,?,?,?,?)',
            ('CB-QA-PROFILE', 'qa-hash', 'Test Student', '2027-01-01 12:00–12:10',
             '[{"id":1,"qty":2,"name":"Plov"}]', 40000, 'Received',
             'counter', '2026-11-28T00:00:00', sid)
        )
        con.commit()
    result = client.get('/account')
    assert result.status_code == 200
    assert b'Plov' in result.data
    assert b'CB-QA-PROFILE' in result.data
