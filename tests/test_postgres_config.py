import os
import subprocess
import sys
from pathlib import Path
import pytest
from database import backend, validated_url

def test_backend_is_explicit_and_url_tls_is_required(monkeypatch):
    monkeypatch.setenv('SOCIALPLAN_DB_BACKEND','postgres')
    assert backend()=='postgres'
    monkeypatch.setenv('SOCIALPLAN_DATABASE_URL','postgresql://test:dummy@db.example.test/db')
    monkeypatch.delenv('SOCIALPLAN_PG_ALLOW_INSECURE_TEST',raising=False)
    with pytest.raises(RuntimeError,match='SOCIALPLAN_DATABASE_URL'):
        validated_url('SOCIALPLAN_DATABASE_URL')
    monkeypatch.setenv('SOCIALPLAN_DATABASE_URL','postgresql://test:dummy@db.example.test/db?sslmode=require')
    assert validated_url('SOCIALPLAN_DATABASE_URL').endswith('sslmode=require')

def test_postgres_missing_url_never_creates_sqlite(tmp_path):
    env={**os.environ,'SOCIALPLAN_DB_BACKEND':'postgres','SOCIALPLAN_DB':str(tmp_path/'forbidden.sqlite3'),'SOCIALPLAN_AUTO_BACKUP':'0'}
    env.pop('SOCIALPLAN_DATABASE_URL',None)
    env.pop('SOCIALPLAN_DATABASE_URL_DIRECT',None)
    r=subprocess.run([sys.executable,'-c','import app'],cwd=Path(__file__).resolve().parents[1],env=env,capture_output=True,text=True)
    assert r.returncode!=0
    assert 'SOCIALPLAN_DATABASE_URL' in r.stderr
    assert not (tmp_path/'forbidden.sqlite3').exists()

def test_registration_code_protects_new_business(tmp_path,monkeypatch):
    import importlib
    from fastapi.testclient import TestClient
    monkeypatch.setenv('SOCIALPLAN_DB',str(tmp_path/'db.sqlite3'))
    monkeypatch.setenv('SOCIALPLAN_REGISTRATION_INVITE','local-test-only')
    sys.modules.pop('app',None)
    a=importlib.import_module('app')
    c=TestClient(a.app)
    payload={'business':'Pilot','email':'pilot@example.test','password':'local test password'}
    assert c.get('/api/health').json()['registration_invite_required']
    assert c.post('/api/register',json=payload).status_code==403
    payload['invite_code']='local-test-only'
    assert c.post('/api/register',json=payload).status_code==201
    assert c.post('/api/login',json={k:payload[k] for k in ('email','password')}).status_code==200
