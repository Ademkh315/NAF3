import os, secrets, hashlib, hmac, re, unicodedata
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from pathlib import Path
from collections import Counter
from math import sqrt

engine=create_engine(os.getenv('DATABASE_URL','sqlite:///naf3.db'))
app=FastAPI(title='NAF3',version='1.0')
ROOT=Path(__file__).parent

def run(sql, **params):
    with engine.begin() as c:
        r=c.execute(text(sql),params)
        return [dict(x) for x in r.mappings()] if r.returns_rows else []

for ddl in [
 'CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id))',
 'CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), question TEXT NOT NULL, zone TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS replies (id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES requests(id), user_id TEXT NOT NULL REFERENCES users(id), body TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, sender TEXT NOT NULL REFERENCES users(id), recipient TEXT NOT NULL REFERENCES users(id), body TEXT NOT NULL, created_at TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS notifications (id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), body TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0)']:
    run(ddl)

def uid(): return str(uuid4())
def now(): return datetime.now(timezone.utc).isoformat()
def digest(password,salt): return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000).hex()
def auth(authorization: str=Header(default='')):
    token=authorization.removeprefix('Bearer ')
    rows=run('SELECT users.id, name, email FROM users JOIN sessions ON users.id=sessions.user_id WHERE token=:t',t=hashlib.sha256(token.encode()).hexdigest())
    if not rows: raise HTTPException(401,'Authentication required')
    return rows[0]
class Register(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=8,max_length=128)
class Login(BaseModel):
    email:str
    password:str=Field(max_length=128)
class Request(BaseModel):
    question:str=Field(min_length=3,max_length=500)
    zone:str=Field(min_length=1,max_length=100)
class Body(BaseModel):
    body:str=Field(min_length=1,max_length=2000)
class Message(Body):
    recipient:str
@app.post('/api/register',status_code=201)
def register(p:Register):
    from sqlalchemy.exc import IntegrityError
    salt=secrets.token_hex(16)
    try: run('INSERT INTO users VALUES (:i,:n,:e,:p)',i=uid(),n=p.name,e=p.email.strip().lower(),p=salt+':'+digest(p.password,salt))
    except IntegrityError: raise HTTPException(409,'Email already registered')
    return {'ok':True}
@app.post('/api/login')
def login(p:Login):
    rows=run('SELECT * FROM users WHERE email=:e',e=p.email.strip().lower())
    if not rows: raise HTTPException(401,'Invalid credentials')
    u=rows[0]; salt,d=u['password'].split(':')
    if not hmac.compare_digest(d,digest(p.password,salt)): raise HTTPException(401,'Invalid credentials')
    token=secrets.token_urlsafe(32)
    run('INSERT INTO sessions VALUES (:t,:u)',t=hashlib.sha256(token.encode()).hexdigest(),u=u['id'])
    return {'token':token,'id':u['id'],'name':u['name']}
@app.post('/api/logout')
def logout(authorization:str=Header(default=''),u=Depends(auth)):
    run('DELETE FROM sessions WHERE token=:t',t=hashlib.sha256(authorization.removeprefix('Bearer ').encode()).hexdigest()); return {'ok':True}
@app.get('/api/requests')
def requests(q:str='',u=Depends(auth)):
    rows=run('SELECT requests.*, users.name FROM requests JOIN users ON users.id=requests.user_id ORDER BY created_at DESC')
    if q:
        def tokens(s): return Counter(re.findall(r'\w+',unicodedata.normalize('NFKD',s.lower()).encode('ascii','ignore').decode()))
        a=tokens(q)
        def score(r):
            b=tokens(r['question']+' '+r['zone']); return sum(a[k]*b[k] for k in a)/(sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values())) or 1)
        rows=sorted((r for r in rows if score(r)>0),key=score,reverse=True)
    return rows
@app.post('/api/requests',status_code=201)
def create(p:Request,u=Depends(auth)):
    i=uid(); run('INSERT INTO requests VALUES (:i,:u,:q,:z,:s,:d)',i=i,u=u['id'],q=p.question,z=p.zone,s='OPEN',d=now()); return {'id':i}
def get_request(i):
    rows=run('SELECT * FROM requests WHERE id=:i',i=i)
    if not rows: raise HTTPException(404,'Request not found')
    return rows[0]
@app.get('/api/requests/{i}')
def detail(i:str,u=Depends(auth)): return get_request(i)
@app.post('/api/requests/{i}/close')
def close(i:str,u=Depends(auth)):
    if get_request(i)['user_id']!=u['id']: raise HTTPException(403,'Owner only')
    run("UPDATE requests SET status='CLOSED' WHERE id=:i",i=i); return {'ok':True}
@app.get('/api/requests/{i}/replies')
def replies(i:str,u=Depends(auth)):
    get_request(i); return run('SELECT replies.*, users.name FROM replies JOIN users ON users.id=replies.user_id WHERE request_id=:i',i=i)
def notify(u,b): run('INSERT INTO notifications VALUES (:i,:u,:b,0)',i=uid(),u=u,b=b)
@app.post('/api/requests/{i}/replies',status_code=201)
def reply(i:str,p:Body,u=Depends(auth)):
    r=get_request(i)
    if r['status']!='OPEN': raise HTTPException(409,'Request closed')
    run('INSERT INTO replies VALUES (:i,:r,:u,:b)',i=uid(),r=i,u=u['id'],b=p.body)
    if r['user_id']!=u['id']: notify(r['user_id'],u['name']+' replied to your request')
    return {'ok':True}
@app.get('/api/users')
def users(u=Depends(auth)): return run('SELECT id,name FROM users WHERE id<>:i',i=u['id'])
@app.get('/api/messages/{other}')
def messages(other:str,u=Depends(auth)):
    return run('SELECT * FROM messages WHERE (sender=:u AND recipient=:o) OR (sender=:o AND recipient=:u) ORDER BY created_at',u=u['id'],o=other)
@app.post('/api/messages',status_code=201)
def message(p:Message,u=Depends(auth)):
    if not run('SELECT id FROM users WHERE id=:i',i=p.recipient): raise HTTPException(404,'User not found')
    run('INSERT INTO messages VALUES (:i,:s,:r,:b,:d)',i=uid(),s=u['id'],r=p.recipient,b=p.body,d=now()); notify(p.recipient,'New message from '+u['name']); return {'ok':True}
@app.get('/api/notifications')
def notifications(u=Depends(auth)): return run('SELECT * FROM notifications WHERE user_id=:u',u=u['id'])
@app.post('/api/notifications/read')
def read(u=Depends(auth)):
    run('UPDATE notifications SET seen=1 WHERE user_id=:u',u=u['id']); return {'ok':True}
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.get('/')
def home(): return FileResponse(ROOT/'static/index.html')
