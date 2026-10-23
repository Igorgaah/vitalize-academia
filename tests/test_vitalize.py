import sqlite3
import time
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import pytest
from conftest import login
from database import connect
from services import reserve, review, now, DomainError

def test_public_schedule(client):
    assert client.get('/').status_code==200
    rows=client.get('/api/classes').json['classes']
    assert len(rows)==9 and rows[0]['instructor']
    assert all('password' not in r and 'email' not in r for r in rows)

def test_csrf_rejects_untrusted_mutation(client):
    response=client.post('/api/login',json={'email':'aluno@vitalize.local','password':'Vitalize123!'})
    assert response.status_code==403

def test_register_login_hash_and_duplicate(client,app):
    h={'X-CSRF-Token':client.get('/api/session').json['csrf']}
    body={'name':'Pessoa Teste','email':'TESTE@example.com','password':'Senha123!'}
    assert client.post('/api/register',json=body,headers=h).status_code==201
    s=client.get('/api/session').json
    assert s['user']['role']=='student' and s['user']['email']=='teste@example.com'
    with connect(app.config['DATABASE']) as db:
        p=db.execute("SELECT password FROM users WHERE email='teste@example.com'").fetchone()[0]
    assert p.startswith(b'$2b$12$') and b'Senha123!' not in p
    assert client.post('/api/register',json=body,headers={'X-CSRF-Token':s['csrf']}).status_code==409

@pytest.mark.parametrize('password',['short','á'*40,None])
def test_invalid_registration_password(client,password):
    h={'X-CSRF-Token':client.get('/api/session').json['csrf']}
    assert client.post('/api/register',json={'name':'Teste','email':'a@b.com','password':password},headers=h).status_code==400

def test_invalid_login_is_generic(client):
    h={'X-CSRF-Token':client.get('/api/session').json['csrf']}
    errors=[]
    for email in ['aluno@vitalize.local','no@example.com']:
        response=client.post('/api/login',json={'email':email,'password':'errada'},headers=h)
        assert response.status_code==401
        errors.append(response.json['error'])
    assert errors[0]==errors[1]

def test_expired_session(client):
    login(client)
    with client.session_transaction() as s:s['last_seen']=time.time()-1801
    assert client.get('/api/reservations').status_code==401
    assert client.get('/api/session').json['user'] is None

@pytest.mark.parametrize('account,path',[
    ('aluno','/api/notifications'),
    ('aluno','/api/reservations'),
    ('gestor','/api/dashboard'),
])
def test_background_poll_does_not_extend_session(client,account,path):
    login(client,account)
    with client.session_transaction() as s: baseline=s['last_seen']
    with patch('app.time.time',return_value=baseline+1799):
        assert client.get(path,headers={'X-Background-Poll':'1'}).status_code==200
    with client.session_transaction() as s: assert s['last_seen']==baseline
    with patch('app.time.time',return_value=baseline+1800):
        assert client.get(path,headers={'X-Background-Poll':'1'}).status_code==401
        assert client.get('/api/session').json['user'] is None


def test_foreground_request_extends_active_session(client):
    login(client)
    with client.session_transaction() as s: baseline=s['last_seen']
    with patch('app.time.time',return_value=baseline+1799):
        assert client.get('/api/reservations').status_code==200
    with patch('app.time.time',return_value=baseline+1801):
        assert client.get('/api/reservations',headers={'X-Background-Poll':'1'}).status_code==200
        with client.session_transaction() as s: assert s['last_seen']==baseline+1799


def test_static_files_do_not_extend_session(client):
    login(client)
    with client.session_transaction() as s: baseline=s['last_seen']
    with patch('app.time.time',return_value=baseline+1799):
        assert client.get('/static/style.css').status_code==200
    with patch('app.time.time',return_value=baseline+1800):
        assert client.get('/api/reservations').status_code==401


def test_logout(client):
    h=login(client)
    assert client.post('/api/logout',json={},headers=h).status_code==200
    assert client.get('/api/reservations').status_code==401

def test_reserve_and_cancel_releases_capacity(client):
    h=login(client)
    r=client.post('/api/reservations',json={'class_id':1},headers=h)
    assert r.status_code==201
    rows=client.get('/api/classes').json['classes']
    assert next(c for c in rows if c['id']==1)['enrolled']==1
    assert client.post(f"/api/reservations/{r.json['id']}/cancel",json={},headers=h).status_code==200
    assert next(c for c in client.get('/api/classes').json['classes'] if c['id']==1)['enrolled']==0
    assert client.post('/api/reservations',json={'class_id':1},headers=h).status_code==201

def test_duplicate_reservation(client):
    h=login(client)
    assert client.post('/api/reservations',json={'class_id':1},headers=h).status_code==201
    assert client.post('/api/reservations',json={'class_id':1},headers=h).status_code==409

def test_past_and_missing_class(client):
    h=login(client)
    assert client.post('/api/reservations',json={'class_id':7},headers=h).status_code==409
    assert client.post('/api/reservations',json={'class_id':999},headers=h).status_code==404

def test_last_seat_concurrency(app):
    path=app.config['DATABASE']
    with connect(path) as db:
        db.execute('UPDATE classes SET capacity=1 WHERE id=1')
        hashed=db.execute('SELECT password FROM users WHERE id=1').fetchone()[0]
        for i in range(16):
            db.execute("INSERT INTO users(name,email,password,role) VALUES (?,?,?,'student')",(f'T{i}',f't{i}@example.com',hashed))
        ids=[r[0] for r in db.execute("SELECT id FROM users WHERE email LIKE '%@example.com'")]
    def attempt(uid):
        try:reserve(path,uid,1);return 201
        except DomainError as e:return e.status
    with ThreadPoolExecutor(max_workers=16) as pool:results=list(pool.map(attempt,ids))
    assert results.count(201)==1 and results.count(409)==15
    with connect(path) as db:assert db.execute('SELECT count(*) FROM reservations WHERE class_id=1').fetchone()[0]==1

def test_cancel_after_deadline(client,app):
    h=login(client)
    rid=client.post('/api/reservations',json={'class_id':1},headers=h).json['id']
    with connect(app.config['DATABASE']) as db:db.execute('UPDATE classes SET starts_at=? WHERE id=1',((now()+timedelta(minutes=30)).isoformat(),))
    assert client.post(f'/api/reservations/{rid}/cancel',json={},headers=h).status_code==409
    assert next(r for r in client.get('/api/reservations').json['reservations'] if r['id']==rid)['status']=='confirmed'

def test_student_cannot_admin_or_attend(client):
    h=login(client)
    assert client.get('/api/admin').status_code==403
    assert client.get('/api/staff').status_code==403
    assert client.post('/api/staff/3/attendance',json={'status':'present'},headers=h).status_code==403

def test_instructor_own_classes_only(client):
    h=login(client,'instrutor')
    rows=client.get('/api/staff').json['reservations']
    assert {r['id'] for r in rows}=={1,2}
    assert client.post('/api/staff/3/attendance',json={'status':'present'},headers=h).status_code==403

def test_attendance_and_review_flow(client):
    h=login(client,'atendente')
    assert client.post('/api/staff/3/attendance',json={'status':'present'},headers=h).status_code==200
    assert client.post('/api/staff/3/attendance',json={'status':'absent'},headers=h).status_code==409
    h=login(client)
    assert client.post('/api/reservations/3/review',json={'class_rating':5,'instructor_rating':4,'comment':'Excelente'},headers=h).status_code==201

def test_review_requires_attendance_and_is_unique(client):
    h=login(client)
    body={'class_rating':4,'instructor_rating':5,'comment':''}
    assert client.post('/api/reservations/3/review',json=body,headers=h).status_code==403
    assert client.post('/api/reservations/1/review',json=body,headers=h).status_code==201
    assert client.post('/api/reservations/1/review',json=body,headers=h).status_code==409
    assert client.post('/api/reservations/2/review',json=body,headers=h).status_code==409

@pytest.mark.parametrize('rating',[0,6,1.5,'5',True])
def test_review_rejects_invalid_ratings(client,rating):
    h=login(client)
    assert client.post('/api/reservations/1/review',json={'class_rating':rating,'instructor_rating':5},headers=h).status_code==400

def test_foreign_reservation_is_hidden(client,app):
    h=login(client)
    with connect(app.config['DATABASE']) as db:
        db.execute('UPDATE reservations SET user_id=4 WHERE id=1')
    assert client.post('/api/reservations/1/review',json={'class_rating':5,'instructor_rating':5},headers=h).status_code==404

def test_profile_and_deletion_request(client):
    h=login(client)
    assert client.put('/api/profile',json={'name':'Novo Nome','email':'novo@example.com','current_password':'errada'},headers=h).status_code==403
    assert client.put('/api/profile',json={'name':'Novo Nome','email':'novo@example.com','current_password':'Vitalize123!'},headers=h).status_code==200
    assert client.get('/api/session').json['user']['name']=='Novo Nome'
    assert client.post('/api/profile/deletion',json={'password':'Vitalize123!'},headers=h).status_code==200
    h=login(client,'gestor')
    assert client.get('/api/admin').json['deletions'][0]['id']==1
    assert client.delete('/api/admin/users/1',json={},headers=h).status_code==200

def test_owner_class_crud_and_manual_cancel(client):
    h=login(client,'gestor')
    body={'title':'Aula Teste','category':'Yoga','instructor_id':2,'starts_at':(now()+timedelta(days=10)).isoformat(),'duration':50,'capacity':10}
    r=client.post('/api/admin/classes',json=body,headers=h);assert r.status_code==201
    cid=r.json['id'];body['capacity']=11
    assert client.put(f'/api/admin/classes/{cid}',json=body,headers=h).status_code==200
    assert client.delete(f'/api/admin/classes/{cid}',json={},headers=h).status_code==200
    h=login(client);client.post('/api/reservations',json={'class_id':1},headers=h)
    h=login(client,'gestor')
    assert client.delete('/api/admin/classes/1',json={},headers=h).status_code==409
    assert client.post('/api/admin/classes/1/cancel',json={},headers=h).status_code==200
    assert next(c for c in client.get('/api/classes').json['classes'] if c['id']==1)['status']=='cancelled'

def test_capacity_cannot_be_reduced_below_enrolled(client,app):
    h=login(client)
    client.post('/api/reservations',json={'class_id':1},headers=h)
    with connect(app.config['DATABASE']) as db:
        db.execute("INSERT INTO reservations(user_id,class_id,status,created_at) VALUES (4,1,'confirmed',?)",(now().isoformat(),))
        c=dict(db.execute('SELECT * FROM classes WHERE id=1').fetchone())
    c['capacity']=1;h=login(client,'gestor')
    assert client.put('/api/admin/classes/1',json=c,headers=h).status_code==409

def test_settings_and_security_headers(client):
    h=login(client,'gestor')
    assert client.put('/api/admin/settings',json={'cancel_minutes':30},headers=h).status_code==200
    assert client.get('/api/session').json['cancel_minutes']==30
    response=client.get('/')
    assert response.headers['X-Frame-Options']=='DENY'
    assert "script-src 'self'" in response.headers['Content-Security-Policy']

def test_reservations_persist_after_restart(app,client):
    h=login(client);client.post('/api/reservations',json={'class_id':1},headers=h)
    from app import create_app
    new=create_app(dict(app.config));c=new.test_client();login(c)
    assert any(r['class_id']==1 for r in c.get('/api/reservations').json['reservations'])
