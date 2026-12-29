"""Application shell shared by independently authored portfolio projects."""
import asyncio
import hashlib
import re
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core import DEMO, ROOT, current_user, database, guard_origin, limit, mail_tick, password_hash, set_session, verify_password


class Account(BaseModel):
    name: str = Field(default="Visitante",min_length=2,max_length=80)
    email: str = Field(min_length=3,max_length=200,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10,max_length=200)


def create_app(name, seed, tick=None, accounts=True):
    @asynccontextmanager
    async def lifespan(app):
        seed()
        async def maintenance():
            while True:
                await asyncio.to_thread(mail_tick)
                if tick:
                    await asyncio.to_thread(tick)
                await asyncio.sleep(10)
        task=asyncio.create_task(maintenance())
        yield
        task.cancel()
    app=FastAPI(title=name+" API",version="1.0.0",lifespan=lifespan)
    @app.middleware("http")
    async def policy(request,call_next):
        if request.method in {"POST","PUT","PATCH","DELETE"} and not request.url.path.startswith('/webhook/'):
            try: guard_origin(request)
            except HTTPException as error: return JSONResponse({"detail":error.detail},error.status_code)
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['Cache-Control']='no-store' if request.url.path.startswith('/api/') else 'no-cache'
        return response
    @app.get('/health')
    def health():
        with database() as db: db.execute('SELECT 1')
        return {"status":"ok","application":name}
    @app.get('/api/config')
    def config(): return {"demo":DEMO,"name":name}
    @app.get('/')
    def home(): return FileResponse(ROOT/'static'/'index.html')
    app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
    if not accounts: return app
    @app.post('/api/register')
    def register(body:Account):
        with database(True) as db:
            limit(db,'register',20)
            email=body.email.strip().lower()
            if db.execute('SELECT id FROM users WHERE email=?',(email,)).fetchone():
                raise HTTPException(409,'Este e-mail já está cadastrado.')
            uid=db.execute('INSERT INTO users(name,email,password) VALUES(?,?,?)',(body.name.strip(),email,password_hash(body.password))).lastrowid
        return set_session(JSONResponse({'ok':True}),uid)
    @app.post('/api/login')
    def login(body:Account):
        with database(True) as db: limit(db,'login:'+hashlib.sha256(body.email.lower().encode()).hexdigest())
        with database() as db: user=db.execute('SELECT * FROM users WHERE email=?',(body.email.lower().strip(),)).fetchone()
        if not user or not verify_password(body.password,user['password']): raise HTTPException(401,'E-mail ou senha incorretos.')
        return set_session(JSONResponse({'ok':True}),user['id'])
    @app.post('/api/demo')
    def demo():
        if not DEMO: raise HTTPException(404,'Demonstração desativada.')
        with database() as db: user=db.execute("SELECT id FROM users WHERE email='demo@example.local'").fetchone()
        if not user: raise HTTPException(404,'Conta demo não disponível.')
        return set_session(JSONResponse({'ok':True}),user[0])
    @app.get('/api/me')
    def me(request:Request):
        with database() as db: user=current_user(request,db)
        return {key:user[key] for key in ['id','name','email']}
    @app.post('/api/logout')
    def logout(request:Request):
        with database(True) as db: db.execute('DELETE FROM sessions WHERE token=?',(hashlib.sha256(request.cookies.get('session','').encode()).hexdigest(),))
        response=JSONResponse({'ok':True});response.delete_cookie('session');return response
    return app


def demo_user(db):
    if not DEMO: return None
    row=db.execute("SELECT id FROM users WHERE email='demo@example.local'").fetchone()
    if row: return row[0]
    return db.execute('INSERT INTO users(name,email,password) VALUES(?,?,?)',('Conta de demonstração','demo@example.local',password_hash(secrets.token_urlsafe(32)))).lastrowid
