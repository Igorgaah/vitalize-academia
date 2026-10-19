import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from conftest import login
from database import connect
from advanced import HolidayClient
from services import DomainError
import pytest


def test_dashboard_scoped_and_authorized(client):
    assert client.get('/api/dashboard').status_code==401
    login(client)
    assert client.get('/api/dashboard').status_code==403
    login(client,'instrutor')
    data=client.get('/api/dashboard').json
    assert {c['id'] for c in data['classes']}=={1,3,5,7,8}
    assert data['summary']['upcoming_classes']==3
    assert data['summary']['reviews']==1
    login(client,'gestor')
    assert len(client.get('/api/dashboard').json['classes'])==9


def test_dashboard_changes_after_reservation(client):
    h=login(client)
    client.post('/api/reservations',json={'class_id':1},headers=h)
    login(client,'gestor')
    m=client.get('/api/dashboard').json['summary']
    assert m['enrolled']==1 and m['occupancy_percent']>0


def test_notifications_are_private_and_persistent(client,app):
    h=login(client)
    client.post('/api/reservations',json={'class_id':1},headers=h)
    data=client.get('/api/notifications').json
    assert data['unread']==1 and 'Yoga' in data['notifications'][0]['message']
    nid=data['notifications'][0]['id']
    assert client.post('/api/notifications/read',json={'through_id':nid},headers=h).status_code==200
    assert client.get('/api/notifications').json['unread']==0
    login(client,'gestor')
    assert client.get('/api/notifications').json['notifications']==[]
    with connect(app.config['DATABASE']) as db:
        assert db.execute('SELECT count(*) FROM notifications WHERE user_id=1').fetchone()[0]==1


def test_manual_cancellation_notifies_students(client):
    h=login(client);client.post('/api/reservations',json={'class_id':1},headers=h)
    h=login(client,'gestor')
    client.post('/api/admin/classes/1/cancel',json={},headers=h)
    login(client)
    assert 'A gestão cancelou' in client.get('/api/notifications').json['notifications'][0]['message']


def test_report_is_aggregate_scoped_and_safe(client,app):
    login(client)
    assert client.get('/api/reports/classes.csv').status_code==403
    login(client,'instrutor')
    with connect(app.config['DATABASE']) as db:db.execute("UPDATE classes SET title='=1+1' WHERE id=1")
    r=client.get('/api/reports/classes.csv');text=r.data.decode('utf-8-sig')
    assert r.status_code==200 and "'=1+1" in text
    assert 'Bruno' not in text and 'aluno@' not in text and 'Aluno Demonstração' not in text
    assert len(text.splitlines())==6


def test_holiday_live_contract_cache_and_no_personal_data(app):
    requests=[]
    def opener(req,timeout):
        requests.append((req.full_url,dict(req.headers),timeout))
        return io.BytesIO(json.dumps([{'date':'2026-12-25','name':'Natal','type':'national'}]).encode())
    client=HolidayClient(app.config['DATABASE'],opener)
    assert client.get(2026)['holidays'][0]['name']=='Natal'
    assert client.get(2026)['stale'] is False
    assert len(requests)==1
    assert requests[0][0]=='https://brasilapi.com.br/api/feriados/v1/2026'
    assert not any(k.lower() in ('cookie','authorization','referer') for k in requests[0][1])


def test_holiday_failure_is_explicit_and_throttled(app):
    calls=[]
    def fail(*args,**kw):calls.append(1);raise OSError('offline')
    holidays=HolidayClient(app.config['DATABASE'],fail)
    for _ in range(2):
        with pytest.raises(DomainError) as error:holidays.get(2026)
        assert error.value.status==503
    assert len(calls)==1


def test_holiday_stale_fallback_and_validation(app):
    path=app.config['DATABASE']
    with connect(path) as db:
        db.execute('INSERT INTO external_cache VALUES (?,?,?)',('holidays:2026','[{"date":"2026-12-25","name":"Natal"}]',time.time()-90000))
    def fail(*a,**kw):raise TimeoutError()
    h=HolidayClient(path,fail)
    assert h.get(2026)['stale'] is True
    with pytest.raises(DomainError):h.get(1800)


def test_holiday_route_scoped_and_does_not_change_classes(client,app):
    login(client);assert client.get('/api/holidays/2026').status_code==403
    login(client,'gestor')
    app.extensions['holidays']=HolidayClient(app.config['DATABASE'],lambda *a,**k:io.BytesIO(b'[]'))
    before=client.get('/api/classes').json
    assert client.get('/api/holidays/2026').status_code==200
    assert client.get('/api/classes').json==before


def test_invalid_external_payload_is_not_trusted(app):
    h=HolidayClient(app.config['DATABASE'],lambda *a,**k:io.BytesIO(b'{"unexpected":"shape"}'))
    with pytest.raises(DomainError) as error:h.get(2026)
    assert error.value.status==503
