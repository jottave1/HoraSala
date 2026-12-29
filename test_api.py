import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient
import core
import server


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();core.DB_PATH=Path(self.temp.name)/'test.db'
        self.ctx=TestClient(server.app);self.client=self.ctx.__enter__();self.client.post('/api/demo')
        self.room=self.client.post('/api/rooms',json={'name':'Sala de teste','capacity':6,'objective':'Teste'}).json()['id']
        self.body={'room':self.room,'title':'Planejamento','start':'2027-01-10T10:00:00-03:00','end':'2027-01-10T11:00:00-03:00'}
    def tearDown(self):self.ctx.__exit__(None,None,None);self.temp.cleanup()
    def test_overlap_variations_and_adjacent_bookings(self):
        self.assertEqual(self.client.post('/api/bookings',json=self.body).status_code,200)
        for start,end in [('10:30','11:30'),('09:30','10:30'),('10:10','10:20'),('09:00','12:00')]:
            body={**self.body,'start':f'2027-01-10T{start}:00-03:00','end':f'2027-01-10T{end}:00-03:00'}
            self.assertEqual(self.client.post('/api/bookings',json=body).status_code,409)
        body={**self.body,'start':'2027-01-10T11:00:00-03:00','end':'2027-01-10T12:00:00-03:00'}
        self.assertEqual(self.client.post('/api/bookings',json=body).status_code,200)
    def test_concurrent_overlap_has_one_winner(self):
        with ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(lambda _:self.client.post('/api/bookings',json=self.body).status_code,range(2)))
        self.assertEqual(sorted(codes),[200,409])
    def test_owner_edit_and_public_reads(self):
        bid=self.client.post('/api/bookings',json=self.body).json()['id']
        self.assertEqual(self.client.put(f'/api/bookings/{bid}',json={**self.body,'title':'Outro título'}).status_code,200)
        self.assertEqual(self.client.put(f'/api/bookings/{bid}',json=self.body).status_code,409)
        self.client.post('/api/register',json={'name':'Outra pessoa','email':'outra@example.com','password':'Outra-senha-2026'})
        self.assertEqual(self.client.delete(f'/api/bookings/{bid}').status_code,403)
        self.client.post('/api/logout');self.assertEqual(self.client.get('/api/bookings?date=2027-01-10').status_code,200)
        self.assertEqual(self.client.post('/api/bookings',json=self.body).status_code,401)
    def test_validation_and_room_cascade(self):
        self.assertEqual(self.client.post('/api/bookings',json={**self.body,'end':self.body['start']}).status_code,422)
        self.assertEqual(self.client.post('/api/rooms',json={'name':'S','capacity':0,'objective':'X'}).status_code,422)
        self.client.post('/api/bookings',json=self.body)
        self.client.delete('/api/rooms/'+str(self.room))
        self.assertEqual(self.client.get('/api/bookings?room='+str(self.room)).json(),[])
        self.assertGreater(len(self.client.get('/api/activity').json()),0)
    def test_brasilia_date_filter(self):
        body={**self.body,'start':'2027-01-11T01:00:00Z','end':'2027-01-11T02:00:00Z'}
        self.client.post('/api/bookings',json=body)
        self.assertEqual(len(self.client.get('/api/bookings?date=2027-01-10&room='+str(self.room)).json()),1)
        self.assertEqual(len(self.client.get('/api/bookings?date=2027-01-11&room='+str(self.room)).json()),0)


if __name__=='__main__':unittest.main()
