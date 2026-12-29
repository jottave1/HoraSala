"""Room scheduling with serialized overlap checks and an auditable change log."""
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

from core import current_user, database, initialize
from platform_app import create_app, demo_user

BRASILIA=timezone(timedelta(hours=-3))
SCHEMA='''
CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY,name TEXT UNIQUE COLLATE NOCASE,capacity INTEGER,objective TEXT,color TEXT);
CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,room INTEGER REFERENCES rooms(id) ON DELETE CASCADE,owner INTEGER REFERENCES users(id),title TEXT,start INTEGER,end INTEGER,version INTEGER DEFAULT 1);
CREATE INDEX IF NOT EXISTS booking_room_start ON bookings(room,start,end);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor INTEGER,action TEXT,entity TEXT,entity_id INTEGER,created INTEGER);
'''


def seed():
    initialize(SCHEMA)
    with database(True) as db:
        uid=demo_user(db)
        if not uid or db.execute('SELECT id FROM rooms').fetchone(): return
        for name,capacity,objective,color in [('Aurora',8,'Reuniões e ideias','#7662c4'),('Horizonte',14,'Apresentações','#397a98'),('Estúdio',4,'Foco e criação','#b98145')]:
            db.execute('INSERT INTO rooms(name,capacity,objective,color) VALUES(?,?,?,?)',(name,capacity,objective,color))
        day=datetime.now(BRASILIA).replace(hour=0,minute=0,second=0,microsecond=0)
        for room,hour,title,length in [(1,9,'Alinhamento da equipe',1),(2,10,'Apresentação de projeto',2),(3,14,'Sessão de criação',2),(1,15,'Planejamento da semana',1)]:
            start=int((day+timedelta(hours=hour)).timestamp())
            db.execute('INSERT INTO bookings(room,owner,title,start,end) VALUES(?,?,?,?,?)',(room,uid,title,start,start+length*3600))


app=create_app('HoraSala',seed)


def audit(db,user,action,entity,eid):
    db.execute('INSERT INTO audit(actor,action,entity,entity_id,created) VALUES(?,?,?,?,?)',(user['id'],action,entity,eid,int(time.time())))


class Room(BaseModel):
    name:str=Field(min_length=2,max_length=80)
    capacity:int=Field(ge=1,le=10000)
    objective:str=Field(min_length=2,max_length=150)
    color:str=Field(default='#7662c4',pattern=r'^#[0-9a-fA-F]{6}$')


@app.get('/api/rooms')
def rooms(search:str=''):
    with database() as db:
        return [dict(row) for row in db.execute('SELECT * FROM rooms WHERE name LIKE ? ORDER BY name',('%'+search[:80]+'%',))]


@app.post('/api/rooms')
def create_room(body:Room,request:Request):
    with database(True) as db:
        user=current_user(request,db)
        try: rid=db.execute('INSERT INTO rooms(name,capacity,objective,color) VALUES(?,?,?,?)',(body.name.strip(),body.capacity,body.objective.strip(),body.color)).lastrowid
        except sqlite3.IntegrityError: raise HTTPException(409,'Já existe uma sala com esse nome.')
        audit(db,user,'criar','sala',rid)
    return {'id':rid}


@app.put('/api/rooms/{rid}')
def edit_room(rid:int,body:Room,request:Request):
    with database(True) as db:
        user=current_user(request,db)
        try: updated=db.execute('UPDATE rooms SET name=?,capacity=?,objective=?,color=? WHERE id=?',(body.name.strip(),body.capacity,body.objective.strip(),body.color,rid)).rowcount
        except sqlite3.IntegrityError: raise HTTPException(409,'Já existe uma sala com esse nome.')
        if not updated: raise HTTPException(404,'Sala não encontrada.')
        audit(db,user,'editar','sala',rid)
    return {'ok':True}


@app.delete('/api/rooms/{rid}')
def delete_room(rid:int,request:Request):
    with database(True) as db:
        user=current_user(request,db)
        if not db.execute('DELETE FROM rooms WHERE id=?',(rid,)).rowcount: raise HTTPException(404,'Sala não encontrada.')
        audit(db,user,'excluir','sala',rid)
    return {'ok':True}


class Booking(BaseModel):
    room:int=Field(ge=1)
    title:str=Field(min_length=2,max_length=120)
    start:datetime
    end:datetime
    version:int=Field(default=1,ge=1)


def booking_times(body):
    if body.start.tzinfo is None or body.end.tzinfo is None: raise HTTPException(422,'Informe o fuso nos dois horários.')
    start,end=int(body.start.timestamp()),int(body.end.timestamp())
    if end<=start: raise HTTPException(422,'O término precisa ocorrer após o início.')
    if end-start>7*86400: raise HTTPException(422,'Uma reserva pode durar no máximo sete dias.')
    return start,end


def no_overlap(db,rid,start,end,ignore=0):
    if not db.execute('SELECT id FROM rooms WHERE id=?',(rid,)).fetchone(): raise HTTPException(404,'Sala não encontrada.')
    row=db.execute('SELECT b.id,b.title,b.start,b.end,u.name FROM bookings b JOIN users u ON u.id=b.owner WHERE room=? AND b.id<>? AND b.start<? AND b.end>? LIMIT 1',(rid,ignore,end,start)).fetchone()
    if row: raise HTTPException(409,{'message':'Este horário já está reservado.','conflict':dict(row)})


@app.get('/api/bookings')
def bookings(request:Request,date:str='',room:int=0,mine:bool=False,search:str=''):
    clauses,args=['1=1'],[]
    with database() as db:
        if mine:
            user=current_user(request,db);clauses.append('b.owner=?');args.append(user['id'])
        if room: clauses.append('b.room=?');args.append(room)
        if date:
            try: start=datetime.strptime(date,'%Y-%m-%d').replace(tzinfo=BRASILIA)
            except ValueError: raise HTTPException(422,'Use a data no formato AAAA-MM-DD.')
            clauses.extend(['b.start<?','b.end>?']);args.extend([int((start+timedelta(days=1)).timestamp()),int(start.timestamp())])
        if search: clauses.append('(r.name LIKE ? OR b.title LIKE ?)');args.extend(['%'+search[:80]+'%']*2)
        return [dict(row) for row in db.execute('SELECT b.*,r.name room_name,r.color,u.name owner_name FROM bookings b JOIN rooms r ON r.id=b.room JOIN users u ON u.id=b.owner WHERE '+' AND '.join(clauses)+' ORDER BY b.start LIMIT 1000',args)]


@app.post('/api/bookings')
def create_booking(body:Booking,request:Request):
    start,end=booking_times(body)
    with database(True) as db:
        user=current_user(request,db)
        no_overlap(db,body.room,start,end)
        bid=db.execute('INSERT INTO bookings(room,owner,title,start,end) VALUES(?,?,?,?,?)',(body.room,user['id'],body.title,start,end)).lastrowid
        audit(db,user,'criar','reserva',bid)
    return {'id':bid}


def own_booking(db,request,bid):
    user=current_user(request,db)
    row=db.execute('SELECT * FROM bookings WHERE id=?',(bid,)).fetchone()
    if not row: raise HTTPException(404,'Reserva não encontrada.')
    if row['owner']!=user['id']: raise HTTPException(403,'Apenas quem criou a reserva pode alterá-la.')
    return user,row


@app.put('/api/bookings/{bid}')
def edit_booking(bid:int,body:Booking,request:Request):
    start,end=booking_times(body)
    with database(True) as db:
        user,row=own_booking(db,request,bid)
        if row['version']!=body.version: raise HTTPException(409,'A reserva mudou. Atualize antes de editar.')
        no_overlap(db,body.room,start,end,bid)
        db.execute('UPDATE bookings SET room=?,title=?,start=?,end=?,version=version+1 WHERE id=?',(body.room,body.title,start,end,bid))
        audit(db,user,'editar','reserva',bid)
    return {'ok':True}


@app.delete('/api/bookings/{bid}')
def delete_booking(bid:int,request:Request):
    with database(True) as db:
        user,_=own_booking(db,request,bid)
        db.execute('DELETE FROM bookings WHERE id=?',(bid,));audit(db,user,'cancelar','reserva',bid)
    return {'ok':True}


@app.get('/api/activity')
def activity(request:Request):
    with database() as db:
        user=current_user(request,db)
        return [dict(row) for row in db.execute('SELECT * FROM audit WHERE actor=? ORDER BY id DESC LIMIT 100',(user['id'],))]


if __name__=='__main__':
    import uvicorn
    uvicorn.run('server:app',host=os.getenv('HOST','127.0.0.1'),port=int(os.getenv('PORT','8103')))
