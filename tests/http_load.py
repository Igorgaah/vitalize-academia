"""Ensaio por HTTP/TCP real, com Waitress, cookies e CSRF, em banco descartável."""
import sys
import json
import math
import tempfile
import threading
import time
import platform
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import build_opener,HTTPCookieProcessor,Request
from urllib.error import HTTPError
from http.cookiejar import CookieJar
from datetime import timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from database import connect
from services import now
from waitress import create_server


def call(client,url,method='GET',body=None,csrf=''):
    data=None if body is None else json.dumps(body).encode()
    request=Request(url,data=data,method=method,headers={'Content-Type':'application/json','X-CSRF-Token':csrf})
    try:
        with client.open(request,timeout=30) as response:return response.status,json.load(response)
    except HTTPError as error:return error.code,json.load(error)


def stats(results):
    times=sorted(r[1] for r in results);n=len(times)
    return {'requests':n,'success':sum(r[0]==201 for r in results),'conflicts':sum(r[0]==409 for r in results),
            'p50_ms':round(times[math.ceil(n*.5)-1],2),'p95_ms':round(times[math.ceil(n*.95)-1],2),'max_ms':round(max(times),2)}


def main():
    with tempfile.TemporaryDirectory() as directory:
        path=str(Path(directory)/'http.db')
        app=create_app({'DATABASE':path,'SECRET_KEY':'http-benchmark-only','DEMO':True})
        with connect(path) as db:
            hashed=db.execute('SELECT password FROM users WHERE id=1').fetchone()[0]
            db.execute('UPDATE classes SET capacity=10 WHERE id=1')
            for i in range(40):
                uid=db.execute("INSERT INTO users(name,email,password,role) VALUES (?,?,?,'student')",(f'HTTP {i}',f'http{i}@example.com',hashed)).lastrowid
                db.execute("INSERT INTO reservations(user_id,class_id,status,created_at) VALUES (?,7,'present',?)",(uid,now().isoformat()))
        server=create_server(app,host='127.0.0.1',port=0,threads=16,expose_tracebacks=False)
        thread=threading.Thread(target=server.run,daemon=True);thread.start()
        base=f'http://127.0.0.1:{server.effective_port}'
        try:
            clients=[];login_times=[]
            for i in range(40):
                client=build_opener(HTTPCookieProcessor(CookieJar()))
                _,session=call(client,base+'/api/session')
                start=time.perf_counter()
                status,_=call(client,base+'/api/login','POST',{'email':f'http{i}@example.com','password':'Vitalize123!'},session['csrf'])
                login_times.append((status,(time.perf_counter()-start)*1000));assert status==200
                _,session=call(client,base+'/api/session')
                _,history=call(client,base+'/api/reservations')
                clients.append((client,session['csrf'],history['reservations'][0]['id']))
            def attempt(item,kind):
                client,csrf,rid=item;start=time.perf_counter()
                url='/api/reservations' if kind=='reserve' else f'/api/reservations/{rid}/review'
                body={'class_id':1} if kind=='reserve' else {'class_rating':5,'instructor_rating':4,'comment':'Carga HTTP real'}
                status,_=call(client,base+url,'POST',body,csrf)
                return status,(time.perf_counter()-start)*1000
            report={'method':'HTTP/TCP real em 127.0.0.1, Waitress 3.0.2 com 16 threads, 40 alunos com login real, cookies e CSRF; banco temporário. Tempos POST medidos do cliente até resposta JSON. Não inclui navegador/renderização nem rede pública.',
                    'environment':platform.platform(),'python':platform.python_version(),'login_max_ms':round(max(t for _,t in login_times),2)}
            for kind in ['reserve','review']:
                with ThreadPoolExecutor(max_workers=16) as pool:results=list(pool.map(lambda item:attempt(item,kind),clients))
                report[kind]=stats(results)
            with connect(path) as db:report['final_occupancy']=db.execute("SELECT count(*) FROM reservations WHERE class_id=1 AND status!='cancelled'").fetchone()[0]
            assert report['reserve']['success']==10 and report['reserve']['conflicts']==30 and report['final_occupancy']==10
            assert report['review']['success']==40
            report['reservation_target_met']=report['reserve']['max_ms']<=2000
            report['review_target_met']=report['review']['max_ms']<=2000
            print(json.dumps(report,ensure_ascii=False,indent=2))
            if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        finally:
            server.task_dispatcher.shutdown();server.close();thread.join(timeout=3)

if __name__=='__main__':main()
