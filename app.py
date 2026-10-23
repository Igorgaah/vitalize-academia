"""Aplicação web local da Academia Vitalize. Execute: python app.py."""
import os
import secrets
import sqlite3
import time
import csv
import io
from pathlib import Path
from functools import wraps
from flask import Flask, g, jsonify, request, session, Response
from database import connect, initialize, notify
from advanced import dashboard, HolidayClient
from services import DomainError, require, identity, password_hash, verify, reserve, cancel, attendance, review, save_class, transaction


def create_app(config=None):
    app=Flask(__name__,static_folder='static')
    instance=Path(__file__).parent/'instance'
    instance.mkdir(exist_ok=True)
    key_file=instance/'secret.key'
    if not key_file.exists():
        try:
            with key_file.open('x',encoding='ascii') as f: f.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or key_file.read_text().strip(),
        DATABASE=str(instance/'vitalize.db'), DEMO=os.environ.get('VITALIZE_DEMO','1')=='1',
        SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',
        SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE','0')=='1',MAX_CONTENT_LENGTH=16384)
    if config: app.config.update(config)
    initialize(app.config['DATABASE'],app.config['DEMO'])
    app.extensions['holidays']=HolidayClient(app.config['DATABASE'])

    def db():
        if 'db' not in g: g.db=connect(app.config['DATABASE'])
        return g.db

    @app.teardown_appcontext
    def close(_):
        if 'db' in g: g.db.close()

    def public_user(u):
        return {k:u[k] for k in ('id','name','email','role','deletion_requested')} if u else None

    @app.before_request
    def protect():
        g.user=None
        if session.get('uid'):
            if time.time()-session.get('last_seen',0)>=1800:
                session.clear()
            else:
                g.user=db().execute('SELECT * FROM users WHERE id=?',(session['uid'],)).fetchone()
                if g.user:
                    # Consultas automáticas não representam atividade do usuário.
                    background=request.method=='GET' and request.headers.get('X-Background-Poll')=='1'
                    if request.path.startswith('/api/') and not background:
                        session['last_seen']=time.time()
                else: session.clear()
        if request.path.startswith('/api/') and request.method in ('POST','PUT','DELETE','PATCH'):
            supplied=request.headers.get('X-CSRF-Token','')
            require(bool(supplied) and secrets.compare_digest(supplied,session.get('csrf','')),'Sessão expirada. Atualize a página e tente novamente.',403)

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'"
        if request.path.startswith('/api/'): response.headers['Cache-Control']='no-store'
        return response

    @app.errorhandler(DomainError)
    def domain(error): return jsonify(error=error.message),error.status

    @app.errorhandler(sqlite3.IntegrityError)
    def conflict(_): return jsonify(error='Registro duplicado ou referência inválida.'),409

    @app.errorhandler(413)
    def too_large(_): return jsonify(error='Dados enviados excedem o limite.'),413

    def auth(*roles):
        def decorator(fn):
            @wraps(fn)
            def wrapped(*a,**kw):
                require(g.user is not None,'Faça login para continuar.',401)
                require(not roles or g.user['role'] in roles,'Você não tem permissão para essa ação.',403)
                return fn(*a,**kw)
            return wrapped
        return decorator

    def data():
        value=request.get_json(silent=True)
        require(isinstance(value,dict),'Envie um objeto JSON válido.')
        return value

    @app.get('/')
    def index(): return app.send_static_file('index.html')

    @app.get('/api/session')
    def current():
        if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
        minutes=int(db().execute("SELECT value FROM settings WHERE key='cancel_minutes'").fetchone()[0])
        return jsonify(user=public_user(g.user),csrf=session['csrf'],cancel_minutes=minutes,demo=app.config['DEMO'])

    @app.post('/api/register')
    def register():
        d=data(); name,email=identity(d); hashed=password_hash(d.get('password'))
        cur=db().execute("INSERT INTO users(name,email,password,role) VALUES (?,?,?,'student')",(name,email,hashed))
        session.clear(); session.update(uid=cur.lastrowid,last_seen=time.time(),csrf=secrets.token_hex(24))
        return jsonify(message='Cadastro realizado.'),201

    @app.post('/api/login')
    def login():
        d=data(); email=str(d.get('email','')).strip().lower()
        u=db().execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
        # Verificação de custo constante, inclusive para contas inexistentes.
        fake=b'$2b$12$R9h/cIPz0gi.URNNX3kh2OPST9/PgBkqquzi.Ss7KIUgO2t0jWMUW'
        valid=verify(d.get('password'),u['password'] if u else fake)
        require(u is not None and valid,'E-mail ou senha inválidos.',401)
        session.clear(); session.update(uid=u['id'],last_seen=time.time(),csrf=secrets.token_hex(24))
        return jsonify(message='Login realizado.')

    @app.post('/api/logout')
    def logout():
        session.clear()
        return jsonify(message='Você saiu da conta.')

    @app.get('/api/classes')
    def classes():
        rows=db().execute('''SELECT c.*,u.name AS instructor,
          (SELECT count(*) FROM reservations r WHERE r.class_id=c.id AND r.status!='cancelled') AS enrolled,
          (SELECT round(avg(v.class_rating),1) FROM reviews v JOIN reservations r ON r.id=v.reservation_id WHERE r.class_id=c.id) AS rating,
          (SELECT round(avg(v.instructor_rating),1) FROM reviews v JOIN reservations r ON r.id=v.reservation_id JOIN classes x ON x.id=r.class_id WHERE x.instructor_id=c.instructor_id) AS instructor_rating
          FROM classes c JOIN users u ON u.id=c.instructor_id ORDER BY c.starts_at''').fetchall()
        return jsonify(classes=[dict(r) for r in rows])

    @app.post('/api/reservations')
    @auth('student')
    def reserve_route():
        d=data(); require(type(d.get('class_id')) is int,'Aula inválida.')
        return jsonify(id=reserve(app.config['DATABASE'],g.user['id'],d['class_id']),message='Sua vaga está reservada!'),201

    @app.get('/api/reservations')
    @auth('student')
    def reservations():
        rows=db().execute('''SELECT r.*,c.title,c.category,c.starts_at,c.duration,c.status AS class_status,u.name AS instructor,
          v.id AS review_id,v.class_rating,v.instructor_rating,v.comment
          FROM reservations r JOIN classes c ON c.id=r.class_id JOIN users u ON u.id=c.instructor_id
          LEFT JOIN reviews v ON v.reservation_id=r.id WHERE r.user_id=? ORDER BY c.starts_at DESC''',(g.user['id'],)).fetchall()
        return jsonify(reservations=[dict(r) for r in rows])

    @app.post('/api/reservations/<int:rid>/cancel')
    @auth('student')
    def cancel_route(rid):
        cancel(app.config['DATABASE'],g.user['id'],rid)
        return jsonify(message='Reserva cancelada. A vaga foi liberada.')

    @app.post('/api/reservations/<int:rid>/review')
    @auth('student')
    def review_route(rid):
        review(app.config['DATABASE'],g.user['id'],rid,data())
        return jsonify(message='Avaliação registrada. Obrigado!'),201

    @app.get('/api/staff')
    @auth('instructor','attendant','owner')
    def staff():
        condition=' AND c.instructor_id=?' if g.user['role']=='instructor' else ''
        args=(g.user['id'],) if condition else ()
        rows=db().execute('''SELECT r.id,r.status,u.name,c.title,c.starts_at,c.duration,c.status AS class_status
         FROM reservations r JOIN users u ON u.id=r.user_id JOIN classes c ON c.id=r.class_id
         WHERE r.status!='cancelled' '''+condition+' ORDER BY c.starts_at DESC,u.name',args).fetchall()
        return jsonify(reservations=[dict(r) for r in rows])

    @app.post('/api/staff/<int:rid>/attendance')
    @auth('instructor','attendant','owner')
    def attendance_route(rid):
        attendance(app.config['DATABASE'],g.user,rid,data().get('status'))
        return jsonify(message='Presença atualizada.')

    @app.put('/api/profile')
    @auth()
    def profile():
        d=data(); name,email=identity(d)
        require(verify(d.get('current_password'),g.user['password']),'Senha atual incorreta.',403)
        hashed=password_hash(d['new_password']) if d.get('new_password') else g.user['password']
        db().execute('UPDATE users SET name=?,email=?,password=? WHERE id=?',(name,email,hashed,g.user['id']))
        return jsonify(message='Perfil atualizado.')

    @app.post('/api/profile/deletion')
    @auth('student')
    def deletion():
        require(verify(data().get('password'),g.user['password']),'Senha incorreta.',403)
        db().execute('UPDATE users SET deletion_requested=1 WHERE id=?',(g.user['id'],))
        return jsonify(message='Solicitação registrada. A gestão realizará a exclusão no protótipo em até 7 dias corridos.')

    @app.get('/api/admin')
    @auth('owner')
    def admin():
        instructors=db().execute("SELECT id,name FROM users WHERE role='instructor'").fetchall()
        deletions=db().execute('SELECT id,name,email FROM users WHERE deletion_requested=1').fetchall()
        return jsonify(instructors=[dict(r) for r in instructors],deletions=[dict(r) for r in deletions])

    @app.get('/api/dashboard')
    @auth('instructor','attendant','owner')
    def dashboard_route():
        return jsonify(dashboard(app.config['DATABASE'],g.user))

    @app.get('/api/reports/classes.csv')
    @auth('instructor','attendant','owner')
    def report_route():
        report=dashboard(app.config['DATABASE'],g.user)
        stream=io.StringIO(newline='');writer=csv.writer(stream,delimiter=';')
        writer.writerow(['Aula','Categoria','Início UTC','Capacidade','Inscritos','Presentes','Ausentes','Avaliações','Nota média','Estado'])
        def safe(value):
            text=str(value if value is not None else '')
            return "'"+text if text.startswith(('=','+','-','@','\t','\r','\n')) else text
        for row in report['classes']:
            writer.writerow([safe(row[k]) for k in ['title','category','starts_at','capacity','enrolled','present','absent','reviews','rating','status']])
        return Response('\ufeff'+stream.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="vitalize-aulas.csv"','Cache-Control':'no-store'})

    @app.get('/api/holidays/<int:year>')
    @auth('instructor','attendant','owner')
    def holidays_route(year):
        return jsonify(app.extensions['holidays'].get(year))

    @app.get('/api/notifications')
    @auth()
    def notifications_route():
        rows=db().execute('SELECT id,message,created_at,read FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 30',(g.user['id'],)).fetchall()
        unread=db().execute('SELECT count(*) FROM notifications WHERE user_id=? AND read=0',(g.user['id'],)).fetchone()[0]
        return jsonify(notifications=[dict(r) for r in rows],unread=unread,poll_seconds=5)

    @app.post('/api/notifications/read')
    @auth()
    def read_notifications():
        through=data().get('through_id')
        require(type(through) is int and through>=0,'Identificador inválido.')
        db().execute('UPDATE notifications SET read=1 WHERE user_id=? AND id<=?',(g.user['id'],through))
        return jsonify(message='Avisos marcados como lidos.')

    @app.post('/api/admin/classes')
    @auth('owner')
    def create_class():
        return jsonify(id=save_class(app.config['DATABASE'],data()),message='Aula criada.'),201

    @app.put('/api/admin/classes/<int:cid>')
    @auth('owner')
    def update_class(cid):
        save_class(app.config['DATABASE'],data(),cid)
        return jsonify(message='Aula atualizada.')

    @app.delete('/api/admin/classes/<int:cid>')
    @auth('owner')
    def delete_class(cid):
        with transaction(app.config['DATABASE']) as conn:
            require(conn.execute('SELECT 1 FROM classes WHERE id=?',(cid,)).fetchone(),'Aula não encontrada.',404)
            require(not conn.execute('SELECT 1 FROM reservations WHERE class_id=?',(cid,)).fetchone(),'Aula com histórico de reservas: use o cancelamento manual.',409)
            conn.execute('DELETE FROM classes WHERE id=?',(cid,))
        return jsonify(message='Aula removida.')

    @app.post('/api/admin/classes/<int:cid>/cancel')
    @auth('owner')
    def cancel_class(cid):
        with transaction(app.config['DATABASE']) as conn:
            c=conn.execute('SELECT * FROM classes WHERE id=?',(cid,)).fetchone()
            require(c is not None,'Aula não encontrada.',404)
            from services import now
            from datetime import datetime
            require(c['status']=='scheduled' and datetime.fromisoformat(c['starts_at'])>now(),'Somente uma aula futura e ativa pode ser cancelada.',409)
            users=conn.execute("SELECT user_id FROM reservations WHERE class_id=? AND status='confirmed'",(cid,)).fetchall()
            conn.execute("UPDATE classes SET status='cancelled' WHERE id=?",(cid,))
            conn.execute("UPDATE reservations SET status='cancelled' WHERE class_id=? AND status='confirmed'",(cid,))
            for user in users:notify(conn,user['user_id'],f'A gestão cancelou a aula {c["title"]}. Sua reserva foi cancelada.')
        return jsonify(message='Aula cancelada por decisão da gestão.')

    @app.put('/api/admin/settings')
    @auth('owner')
    def settings():
        value=data().get('cancel_minutes')
        require(type(value) is int and 0<=value<=1440,'Prazo deve ser de 0 a 1440 minutos.')
        db().execute("UPDATE settings SET value=? WHERE key='cancel_minutes'",(str(value),))
        return jsonify(message='Prazo de cancelamento atualizado.')

    @app.delete('/api/admin/users/<int:uid>')
    @auth('owner')
    def delete_user(uid):
        with transaction(app.config['DATABASE']) as conn:
            require(conn.execute("SELECT 1 FROM users WHERE id=? AND role='student' AND deletion_requested=1",(uid,)).fetchone(),
                    'Aluno sem solicitação de exclusão.',409)
            conn.execute('DELETE FROM users WHERE id=?',(uid,))
        return jsonify(message='Conta, reservas e avaliações excluídas do banco ativo.')

    return app


if __name__=='__main__':
    app=create_app()
    port=int(os.environ.get('PORT','5000'))
    print(f'Vitalize disponível em http://127.0.0.1:{port}')
    app.run(host='127.0.0.1',port=port,debug=False)
