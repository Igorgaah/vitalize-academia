"""Relatórios agregados e integração pública sem transmitir dados dos alunos."""
import json
import threading
import time
from datetime import date
from urllib.request import Request, urlopen
from database import connect
from services import DomainError, require, now


def dashboard(path, actor):
    require(actor['role'] in ('owner','attendant','instructor'),'Acesso restrito à equipe.',403)
    where=' WHERE c.instructor_id=?' if actor['role']=='instructor' else ''
    params=(actor['id'],) if where else ()
    with connect(path) as db:
        rows=db.execute('''SELECT c.id,c.title,c.category,c.starts_at,c.capacity,c.status,
          (SELECT count(*) FROM reservations r WHERE r.class_id=c.id AND r.status!='cancelled') AS enrolled,
          (SELECT count(*) FROM reservations r WHERE r.class_id=c.id AND r.status='present') AS present,
          (SELECT count(*) FROM reservations r WHERE r.class_id=c.id AND r.status='absent') AS absent,
          (SELECT count(*) FROM reviews v JOIN reservations r ON r.id=v.reservation_id WHERE r.class_id=c.id) AS reviews,
          (SELECT round(avg(v.class_rating),2) FROM reviews v JOIN reservations r ON r.id=v.reservation_id WHERE r.class_id=c.id) AS rating
          FROM classes c'''+where+' ORDER BY c.starts_at',params).fetchall()
    items=[dict(r) for r in rows]
    future=[r for r in items if r['status']=='scheduled' and r['starts_at']>now().isoformat()]
    capacity=sum(r['capacity'] for r in future);enrolled=sum(r['enrolled'] for r in future)
    reviews=sum(r['reviews'] for r in items)
    return {'updated_at':now().isoformat(),'classes':items,'summary':{
        'upcoming_classes':len(future),'capacity':capacity,'enrolled':enrolled,
        'occupancy_percent':round(100*enrolled/capacity,1) if capacity else 0,
        'confirmed_attendance':sum(r['present'] for r in items),
        'recorded_absences':sum(r['absent'] for r in items),'reviews':reviews,
        'average_rating':round(sum((r['rating'] or 0)*r['reviews'] for r in items)/reviews,2) if reviews else None}}


class HolidayClient:
    """Cache de 24 h, timeout e fallback explícito para falha da BrasilAPI."""
    def __init__(self,path,opener=None):
        self.path=path;self.opener=opener or urlopen
        self.lock=threading.Lock();self.failed={}

    def get(self,year):
        require(type(year) is int and 1900<=year<=2199,'Ano deve estar entre 1900 e 2199.')
        key=f'holidays:{year}'
        with self.lock:
            with connect(self.path) as db:
                cache=db.execute('SELECT * FROM external_cache WHERE key=?',(key,)).fetchone()
            if cache and time.time()-cache['updated_at']<86400:
                return self.result(cache,year,False)
            if time.monotonic()-self.failed.get(year,-100)<30:
                if cache:return self.result(cache,year,True)
                raise DomainError('Calendário externo indisponível. A grade e as reservas continuam funcionando.',503)
            try:
                req=Request(f'https://brasilapi.com.br/api/feriados/v1/{year}',headers={'User-Agent':'Vitalize-Academic/1.1','Accept':'application/json'})
                with self.opener(req,timeout=4) as response:
                    raw=response.read(131073)
                require(len(raw)<=131072,'Resposta externa excedeu o limite.',502)
                data=json.loads(raw)
                require(isinstance(data,list) and len(data)<=100,'Resposta externa inválida.',502)
                items=[]
                for item in data:
                    day=date.fromisoformat(item['date'])
                    require(day.year==year and isinstance(item['name'],str) and len(item['name'])<=200,'Calendário externo inválido.',502)
                    items.append({'date':day.isoformat(),'name':item['name']})
                payload=json.dumps(sorted(items,key=lambda i:i['date']),ensure_ascii=False)
                updated=time.time()
                with connect(self.path) as db:
                    db.execute('INSERT INTO external_cache(key,payload,updated_at) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at',(key,payload,updated))
                return self.result({'payload':payload,'updated_at':updated},year,False)
            except Exception:
                self.failed[year]=time.monotonic()
                if cache:return self.result(cache,year,True)
                raise DomainError('Calendário externo indisponível. A grade e as reservas continuam funcionando.',503) from None

    @staticmethod
    def result(cache,year,stale):
        return {'year':year,'holidays':json.loads(cache['payload']),'source':'BrasilAPI',
                'source_url':f'https://brasilapi.com.br/api/feriados/v1/{year}',
                'cached_at':cache['updated_at'],'stale':stale,
                'notice':'Dados informativos. A gestão decide os horários; nenhum feriado cancela aulas automaticamente.'}
