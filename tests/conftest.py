import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from app import create_app

@pytest.fixture
def app(tmp_path):
    return create_app({'TESTING':True,'DATABASE':str(tmp_path/'test.db'),'SECRET_KEY':'test-only-secret','DEMO':True})

@pytest.fixture
def client(app):
    return app.test_client()

def login(client,account='aluno'):
    token=client.get('/api/session').json['csrf']
    response=client.post('/api/login',json={'email':account+'@vitalize.local','password':'Vitalize123!'},headers={'X-CSRF-Token':token})
    assert response.status_code==200
    return {'X-CSRF-Token':client.get('/api/session').json['csrf']}
