import os,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
folder=tempfile.TemporaryDirectory()
os.environ['DATABASE_URL']='sqlite:///'+folder.name+'/test.db'
from main import app
from fastapi.testclient import TestClient
c=TestClient(app)
def test_flow():
    def account(n):
        p={'name':n,'email':n+'@example.com','password':'password123'}
        assert c.post('/api/register',json=p).status_code==201
        d=c.post('/api/login',json=p).json();return {'Authorization':'Bearer '+d['token']},d['id']
    a,aid=account('Alice');b,bid=account('Bob')
    assert c.get('/api/requests').status_code==401
    r=c.post('/api/requests',headers=a,json={'question':'Need a bicycle','zone':'Tunis'});assert r.status_code==201;i=r.json()['id']
    assert len(c.get('/api/requests?q=bicycle',headers=b).json())==1
    assert c.post(f'/api/requests/{i}/replies',headers=b,json={'body':'I can help'}).status_code==201
    assert c.get('/api/notifications',headers=a).json()
    assert c.post(f'/api/requests/{i}/close',headers=b).status_code==403
    assert c.post('/api/messages',headers=b,json={'recipient':aid,'body':'Hello'}).status_code==201
    assert c.get('/api/messages/'+bid,headers=a).json()[0]['body']=='Hello'
    assert c.post(f'/api/requests/{i}/close',headers=a).status_code==200
    assert c.post('/api/logout',headers=a).status_code==200
    assert c.get('/api/requests',headers=a).status_code==401
    assert c.get('/').status_code==200
