"""Carga local controlada na API Flask; não representa homologação em produção."""
import sys
import json
import tempfile
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from database import connect

def main():
    with tempfile.TemporaryDirectory() as directory:
        app=create_app({'TESTING':True,'DATABASE':str(Path(directory)/'load.db'),'SECRET_KEY':'load-only','DEMO':True})
        with connect(app.config['DATABASE']) as db:
            hashed=db.execute('SELECT password FROM users WHERE id=1').fetchone()[0]
            db.execute('UPDATE classes SET capacity=10 WHERE id=1')
            ids=[]
            for i in range(40):
                uid=db.execute("INSERT INTO users(name,email,password,role) VALUES (?,?,?,'student')",(f'Carga {i}',f'carga{i}@example.com',hashed)).lastrowid
                db.execute("INSERT INTO reservations(user_id,class_id,status,created_at) VALUES (?,7,'present',datetime('now'))",(uid,))
                ids.append(uid)
        def attempt(item,kind):
            client=app.test_client()
            with client.session_transaction() as s:s.update(uid=item,last_seen=time.time(),csrf='load-csrf')
            start=time.perf_counter()
            if kind=='reserve':r=client.post('/api/reservations',json={'class_id':1},headers={'X-CSRF-Token':'load-csrf'})
            else:
                with connect(app.config['DATABASE']) as db:rid=db.execute('SELECT id FROM reservations WHERE user_id=? AND class_id=7',(item,)).fetchone()[0]
                r=client.post(f'/api/reservations/{rid}/review',json={'class_rating':5,'instructor_rating':4},headers={'X-CSRF-Token':'load-csrf'})
            return r.status_code,(time.perf_counter()-start)*1000
        report={'method':'API Flask in-process, 40 alunos, 16 threads, SQLite temporário, autenticação prévia simulada; sem rede, renderização ou login no tempo medido.'}
        for kind in ['reserve','review']:
            with ThreadPoolExecutor(max_workers=16) as pool:results=list(pool.map(lambda uid:attempt(uid,kind),ids))
            times=sorted(t for _,t in results)
            report[kind]={'requests':40,'success':sum(s==201 for s,_ in results),'conflicts':sum(s==409 for s,_ in results),'p50_ms':round(median(times),2),'p95_ms':round(times[37],2),'max_ms':round(max(times),2)}
        with connect(app.config['DATABASE']) as db:report['active_in_capacity_10']=db.execute("SELECT count(*) FROM reservations WHERE class_id=1 AND status='confirmed'").fetchone()[0]
        assert report['reserve']['success']==10 and report['active_in_capacity_10']==10
        assert report['review']['success']==40
        print(json.dumps(report,ensure_ascii=False,indent=2))
        if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
