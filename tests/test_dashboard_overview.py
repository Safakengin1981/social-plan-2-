import os,sys,tempfile,importlib
from pathlib import Path
from datetime import datetime,timedelta,timezone
from fastapi.testclient import TestClient

def test_dashboard_overview_isolation():
    with tempfile.TemporaryDirectory() as d:
        os.environ['SOCIALPLAN_DB']=str(Path(d)/'db.sqlite3')
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        sys.modules.pop('app',None)
        a=importlib.import_module('app');c=TestClient(a.app)
        def auth(label):
            email=f'{label}@example.test';pw='correct horse battery staple'
            assert c.post('/api/register',json={'business':label,'email':email,'password':pw}).status_code==201
            return {'Authorization':'Bearer '+c.post('/api/login',json={'email':email,'password':pw}).json()['token']}
        h1=auth('first');h2=auth('second')
        assert c.get('/api/dashboard/overview').status_code==401
        when=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
        assert c.post('/api/posts',json={'caption':'Private upcoming','scheduled_at':when},headers=h1).status_code==201
        one=c.get('/api/dashboard/overview',headers=h1);two=c.get('/api/dashboard/overview',headers=h2)
        assert one.status_code==200 and two.status_code==200
        assert one.json()['pending_approval']==1
        assert len(one.json()['upcoming'])==1
        assert two.json()['pending_approval']==0 and two.json()['upcoming']==[]
        assert 'Instagram' in one.json()['alerts'][0]


def test_dashboard_overview_counts_all_posts_and_orders_by_actual_time(tmp_path, monkeypatch):
    monkeypatch.setenv('SOCIALPLAN_DB',str(tmp_path/'db.sqlite3'))
    sys.modules.pop('app',None)
    a=importlib.import_module('app'); c=TestClient(a.app)
    email='bulk@example.test'; pw='correct horse battery staple'
    assert c.post('/api/register',json={'business':'Bulk','email':email,'password':pw}).status_code==201
    h={'Authorization':'Bearer '+c.post('/api/login',json={'email':email,'password':pw}).json()['token']}
    now=datetime.now(timezone.utc)
    past=(now-timedelta(days=1)).isoformat()
    future=now+timedelta(days=1)
    with a.db() as conn:
        uid,bid=conn.execute('SELECT id,business_id FROM users WHERE email=?',(email,)).fetchone()
        data=[(bid,uid,'draft',past,'draft',past)]*205
        data += [(bid,uid,'late',past,'approved',past)]*202
        data += [(bid,uid,'early',future.astimezone(timezone(timedelta(hours=3))).isoformat(),'approved',past),
                 (bid,uid,'later',(future+timedelta(hours=1)).isoformat(),'draft',past)]
        data += [(bid,uid,'more',(future+timedelta(hours=n)).isoformat(),'approved',past) for n in range(2,10)]
        conn.executemany('INSERT INTO posts(business_id,creator_id,caption,scheduled_at,status,created_at) VALUES(?,?,?,?,?,?)',data)
    result=c.get('/api/dashboard/overview',headers=h)
    assert result.status_code==200
    data=result.json()
    assert data['pending_approval']==206
    assert data['approved_past_due']==202
    assert len(data['upcoming'])==8
    assert [p['caption'] for p in data['upcoming'][:2]]==['early','later']


def test_dashboard_ui_matches_release_version():
    index=(Path(__file__).resolve().parents[1]/'static'/'index.html').read_text()
    assert 'İçerik Yönetim Paneli v5.9' in index
    assert 'İçerik Yönetim Paneli v3.2' not in index
