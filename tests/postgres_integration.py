"""Run against a DISPOSABLE PostgreSQL instance only (CI service or isolated test).
No database credentials, generated passwords, or tokens are printed.
"""
import os, sys, tempfile, subprocess, json, uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet

assert os.environ.get('SOCIALPLAN_PG_INTEGRATION_TEST')=='1', 'Explicit isolated test opt-in required'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
os.environ['SOCIALPLAN_DB_BACKEND']='postgres'
os.environ['SOCIALPLAN_AUTO_BACKUP']='0'
os.environ['SOCIALPLAN_TOKEN_KEY']=Fernet.generate_key().decode()
os.environ['SOCIALPLAN_REGISTRATION_INVITE']='local-integration-test'
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)
    os.environ['SOCIALPLAN_DB']=str(tmp/'forbidden.sqlite3')
    os.environ['SOCIALPLAN_MEDIA']=str(tmp/'forbidden-media')
    import app
    assert app.POSTGRES
    client=TestClient(app.app)
    assert client.get('/api/ready').json()['backend']=='postgres'
    unique=uuid.uuid4().hex[:12]
    pw='integration password '+unique
    def auth(label):
        email=f'{label}-{unique}@example.test'
        payload={'business':label,'email':email,'password':pw}
        assert client.post('/api/register',json=payload).status_code==403
        assert client.post('/api/register',json={**payload,'invite_code':'local-integration-test'}).status_code==201
        r=client.post('/api/login',json={'email':email,'password':pw})
        assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']},email
    a,email=auth('one'); b,_=auth('two')
    valid=b'\x89PNG\r\n\x1a\n'+b'postgres test image bytes'
    media=client.post('/api/media',headers=a,files={'file':('test.png',valid,'image/png')})
    assert media.status_code==201,media.text
    mid=media.json()['id']
    assert client.get(f'/api/media/{mid}',headers=a).content==valid
    assert client.get(f'/api/media/{mid}',headers=b).status_code==404
    when=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
    r=client.post('/api/posts',headers=a,json={'caption':'Persistent sample','scheduled_at':when,'media_id':mid})
    assert r.status_code==201,r.text
    post=r.json()['id']
    assert client.get('/api/posts',headers=b).json()==[]
    assert client.get('/api/dashboard/overview',headers=a).json()['pending_approval']==1
    assert client.post(f'/api/posts/{post}/approve',headers=a).status_code==200
    job=client.post(f'/api/admin/publishing-queue/{post}/prepare',headers=a)
    assert job.status_code==201,job.text
    duplicate=client.post(f'/api/admin/publishing-queue/{post}/prepare',headers=a)
    assert duplicate.json()['job_id']==job.json()['job_id'] and not duplicate.json()['created']
    assert 'Persistent sample' in client.get('/api/posts/export.csv',headers=a).text
    assert client.get('/api/admin/backup-status',headers=a).json()['healthy'] is False
    with app.db() as c:
        user=c.execute('SELECT business_id FROM users WHERE email=?',(email,)).fetchone()
        from token_vault import save_token,load_token,delete_token
        save_token(c,user['business_id'],'instagram','synthetic-test-token')
        assert load_token(c,user['business_id'],'instagram')=='synthetic-test-token'
        delete_token(c,user['business_id'],'instagram')
    # Start a wholly new Python process on the same remote connection but a different
    # (nonexistent) local database/media path; both user and media survive.
    env={**os.environ,'SOCIALPLAN_DB':str(tmp/'fresh.sqlite3'),'SOCIALPLAN_MEDIA':str(tmp/'fresh-media')}
    test_code="""import json,sys
from fastapi.testclient import TestClient
from app import app
data=json.load(sys.stdin)
c=TestClient(app)
r=c.post('/api/login',json={'email':data['email'],'password':data['password']})
assert r.status_code==200
h={'Authorization':'Bearer '+r.json()['token']}
assert any(p['id']==data['post'] and p['status']=='approved' for p in c.get('/api/posts',headers=h).json())
assert c.get('/api/media/'+str(data['mid']),headers=h).content.hex()==data['hex']
"""
    check=subprocess.run([sys.executable,'-c',test_code],cwd=root,env=env,
        input=json.dumps({'email':email,'password':pw,'post':post,'mid':mid,'hex':valid.hex()}),
        text=True,capture_output=True)
    assert check.returncode==0,check.stderr
    assert not list(tmp.iterdir()),list(tmp.iterdir())
print('PASS PostgreSQL: sign-in, tenant isolation, media, approval, idempotency, export, new-process persistence; no SQLite fallback')
