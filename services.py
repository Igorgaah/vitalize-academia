"""Regras de domínio. As operações críticas são transacionais no servidor."""
import re
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import bcrypt
from database import connect, notify


class DomainError(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status


def now():
    return datetime.now(timezone.utc)


@contextmanager
def transaction(path):
    db = connect(path)
    try:
        db.execute('BEGIN IMMEDIATE')
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def require(condition, message, status=400):
    if not condition:
        raise DomainError(message, status)


def identity(data):
    name = str(data.get('name','')).strip()
    email = str(data.get('email','')).strip().lower()
    require(2 <= len(name) <= 100, 'Informe um nome de 2 a 100 caracteres.')
    require(len(email) <= 200 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email), 'Informe um e-mail válido.')
    return name, email


def password_hash(password):
    require(isinstance(password,str) and 8 <= len(password) and len(password.encode()) <= 72,
            'A senha deve ter pelo menos 8 caracteres e no máximo 72 bytes.')
    return bcrypt.hashpw(password.encode(),bcrypt.gensalt(rounds=12))


def verify(password, hashed):
    return isinstance(password,str) and len(password.encode()) <= 72 and bcrypt.checkpw(password.encode(),hashed)


def reserve(path, user_id, class_id):
    with transaction(path) as db:
        c=db.execute('SELECT * FROM classes WHERE id=?',(class_id,)).fetchone()
        require(c is not None,'Aula não encontrada.',404)
        require(c['status']=='scheduled' and datetime.fromisoformat(c['starts_at']) > now(),'Aula indisponível para reserva.',409)
        exists=db.execute("SELECT 1 FROM reservations WHERE user_id=? AND class_id=? AND status!='cancelled'",(user_id,class_id)).fetchone()
        require(not exists,'Você já possui uma reserva nessa aula.',409)
        used=db.execute("SELECT count(*) FROM reservations WHERE class_id=? AND status!='cancelled'",(class_id,)).fetchone()[0]
        require(used<c['capacity'],'Turma lotada.',409)
        cur=db.execute("INSERT INTO reservations(user_id,class_id,status,created_at) VALUES (?,?,'confirmed',?)",(user_id,class_id,now().isoformat()))
        notify(db,user_id,f'Reserva confirmada: {c["title"]}.')
        return cur.lastrowid


def cancel(path, user_id, reservation_id):
    with transaction(path) as db:
        r=db.execute('SELECT r.*,c.starts_at FROM reservations r JOIN classes c ON c.id=r.class_id WHERE r.id=? AND r.user_id=?',(reservation_id,user_id)).fetchone()
        require(r is not None,'Reserva não encontrada.',404)
        require(r['status']=='confirmed','Somente reservas confirmadas podem ser canceladas.',409)
        minutes=int(db.execute("SELECT value FROM settings WHERE key='cancel_minutes'").fetchone()[0])
        require(now() <= datetime.fromisoformat(r['starts_at'])-timedelta(minutes=minutes),
                f'Cancelamento permitido até {minutes} minutos antes da aula.',409)
        db.execute("UPDATE reservations SET status='cancelled' WHERE id=?",(reservation_id,))
        notify(db,user_id,'Sua reserva foi cancelada e a vaga foi liberada.')


def attendance(path, actor, reservation_id, status):
    require(actor['role'] in ('instructor','attendant','owner'),'Acesso restrito à equipe.',403)
    require(status in ('present','absent'),'Presença inválida.')
    with transaction(path) as db:
        r=db.execute('SELECT r.*,c.instructor_id,c.starts_at,c.status AS class_status FROM reservations r JOIN classes c ON c.id=r.class_id WHERE r.id=?',(reservation_id,)).fetchone()
        require(r is not None,'Reserva não encontrada.',404)
        require(actor['role']!='instructor' or r['instructor_id']==actor['id'],'Essa turma pertence a outro instrutor.',403)
        require(r['class_status']=='scheduled' and datetime.fromisoformat(r['starts_at']) <= now(),'A aula ainda não começou ou foi cancelada.',409)
        require(r['status']=='confirmed','A presença dessa reserva já foi finalizada.',409)
        db.execute('UPDATE reservations SET status=? WHERE id=?',(status,reservation_id))
        notify(db,r['user_id'],'Presença confirmada. Após o término da aula, você pode avaliar.' if status=='present' else 'Ausência registrada pela equipe.')


def review(path, user_id, reservation_id, data):
    a,b=data.get('class_rating'),data.get('instructor_rating')
    require(type(a) is int and type(b) is int and 1<=a<=5 and 1<=b<=5,'As duas notas devem ser inteiros de 1 a 5.')
    comment=str(data.get('comment','')).strip()
    require(len(comment)<=1000,'Comentário limitado a 1.000 caracteres.')
    with transaction(path) as db:
        r=db.execute('SELECT r.*,c.starts_at,c.duration FROM reservations r JOIN classes c ON c.id=r.class_id WHERE r.id=? AND r.user_id=?',(reservation_id,user_id)).fetchone()
        require(r is not None,'Reserva não encontrada.',404)
        require(r['status']=='present','Somente alunos com presença confirmada podem avaliar.',403)
        require(now()>=datetime.fromisoformat(r['starts_at'])+timedelta(minutes=r['duration']),'Aguarde o término da aula para avaliar.',409)
        require(not db.execute('SELECT 1 FROM reviews WHERE reservation_id=?',(reservation_id,)).fetchone(),'Essa aula já foi avaliada.',409)
        db.execute('INSERT INTO reviews(reservation_id,class_rating,instructor_rating,comment,created_at) VALUES (?,?,?,?,?)',
                   (reservation_id,a,b,comment,now().isoformat()))
        notify(db,user_id,'Sua avaliação foi registrada. Obrigado pelo retorno!')


def class_fields(db, data):
    title=str(data.get('title','')).strip(); category=str(data.get('category','')).strip()
    require(2<=len(title)<=100 and 2<=len(category)<=50,'Informe título e categoria válidos.')
    try:
        instructor=int(data['instructor_id']); capacity=int(data['capacity']); duration=int(data['duration'])
        start=datetime.fromisoformat(data['starts_at'])
    except (KeyError,ValueError,TypeError):
        raise DomainError('Horário, instrutor, duração ou capacidade inválidos.')
    require(start.tzinfo is not None,'O horário deve conter o fuso horário.')
    require(1<=capacity<=500 and 15<=duration<=240,'Capacidade: 1 a 500. Duração: 15 a 240 minutos.')
    require(start>now(),'Informe um horário futuro.')
    require(db.execute("SELECT 1 FROM users WHERE id=? AND role='instructor'",(instructor,)).fetchone(),'Instrutor inválido.')
    return title,category,instructor,start.astimezone(timezone.utc).isoformat(),duration,capacity


def save_class(path, data, class_id=None):
    with transaction(path) as db:
        fields=class_fields(db,data)
        if class_id is None:
            return db.execute('INSERT INTO classes(title,category,instructor_id,starts_at,duration,capacity) VALUES (?,?,?,?,?,?)',fields).lastrowid
        c=db.execute('SELECT * FROM classes WHERE id=?',(class_id,)).fetchone()
        require(c is not None,'Aula não encontrada.',404)
        require(c['status']=='scheduled' and datetime.fromisoformat(c['starts_at'])>now(),'Somente aulas futuras e ativas podem ser editadas.',409)
        count=db.execute("SELECT count(*) FROM reservations WHERE class_id=? AND status!='cancelled'",(class_id,)).fetchone()[0]
        require(fields[-1]>=count,'Capacidade menor que o número de inscritos.',409)
        require(not count or (fields[2]==c['instructor_id'] and fields[3]==c['starts_at']),
                'Com inscritos, mantenha horário e instrutor; cancele manualmente a aula se necessário.',409)
        db.execute('UPDATE classes SET title=?,category=?,instructor_id=?,starts_at=?,duration=?,capacity=? WHERE id=?',fields+(class_id,))
        return class_id
