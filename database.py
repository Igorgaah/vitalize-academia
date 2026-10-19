"""Persistência SQLite e dados fictícios para demonstração local."""
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
import bcrypt


class Connection(sqlite3.Connection):
    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def connect(path):
    db = sqlite3.connect(path, timeout=15, isolation_level=None, factory=Connection)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA busy_timeout=15000')
    return db


SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
 password BLOB NOT NULL, role TEXT NOT NULL CHECK(role IN ('student','instructor','attendant','owner')),
 deletion_requested INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS classes (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
 instructor_id INTEGER NOT NULL REFERENCES users(id), starts_at TEXT NOT NULL,
 duration INTEGER NOT NULL CHECK(duration BETWEEN 15 AND 240),
 capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 500),
 status TEXT NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled','cancelled'))
);
CREATE TABLE IF NOT EXISTS reservations (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 class_id INTEGER NOT NULL REFERENCES classes(id),
 status TEXT NOT NULL CHECK(status IN ('confirmed','cancelled','present','absent')),
 created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_reservation
 ON reservations(user_id,class_id) WHERE status != 'cancelled';
CREATE TABLE IF NOT EXISTS reviews (
 id INTEGER PRIMARY KEY, reservation_id INTEGER NOT NULL UNIQUE REFERENCES reservations(id) ON DELETE CASCADE,
 class_rating INTEGER NOT NULL CHECK(class_rating BETWEEN 1 AND 5),
 instructor_rating INTEGER NOT NULL CHECK(instructor_rating BETWEEN 1 AND 5),
 comment TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT OR IGNORE INTO settings VALUES ('cancel_minutes','60');
CREATE TABLE IF NOT EXISTS notifications (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 message TEXT NOT NULL, created_at TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS notifications_user ON notifications(user_id,id);
CREATE TABLE IF NOT EXISTS external_cache (
 key TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at REAL NOT NULL
);
'''


def notify(db, user_id, message):
    db.execute('INSERT INTO notifications(user_id,message,created_at) VALUES (?,?,?)',
               (user_id,message,datetime.now(timezone.utc).isoformat()))


def initialize(path, demo=True):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(SCHEMA)
        if not demo or db.execute('SELECT count(*) FROM users').fetchone()[0]:
            return
        # Todas as contas abaixo são fictícias e usam a mesma senha de demonstração.
        hashed = bcrypt.hashpw(b'Vitalize123!', bcrypt.gensalt(rounds=12))
        for name, email, role in [
            ('Aluno Demonstração','aluno@vitalize.local','student'),
            ('Marina Costa','instrutor@vitalize.local','instructor'),
            ('Recepção Vitalize','atendente@vitalize.local','attendant'),
            ('Gestão Vitalize','gestor@vitalize.local','owner'),
            ('Bruno Lima','bruno@vitalize.local','instructor')]:
            db.execute('INSERT INTO users(name,email,password,role) VALUES (?,?,?,?)',(name,email,hashed,role))
        now = datetime.now(timezone.utc).replace(second=0,microsecond=0)
        examples = [('Yoga - Equilíbrio','Yoga',2,1,12),('Funcional - Energia','Funcional',5,2,16),
                    ('Spinning - Ritmo','Spinning',2,3,10),('Musculação assistida','Musculação',5,4,20),
                    ('Yoga - Respiração','Yoga',2,5,12),('Funcional - Circuito','Funcional',5,6,16),
                    ('Yoga - Aula concluída','Yoga',2,-2,12),('Spinning - Aula concluída','Spinning',2,-3,10),
                    ('Funcional - Confirmar presença','Funcional',5,-1,16)]
        for title,category,instructor,day,capacity in examples:
            start=(now+timedelta(days=day)).isoformat()
            db.execute('INSERT INTO classes(title,category,instructor_id,starts_at,duration,capacity) VALUES (?,?,?,?,?,?)',
                       (title,category,instructor,start,50,capacity))
        for class_id,status in [(7,'present'),(8,'present'),(9,'confirmed')]:
            db.execute('INSERT INTO reservations(user_id,class_id,status,created_at) VALUES (1,?,?,?)',
                       (class_id,status,now.isoformat()))
        db.execute('INSERT INTO reviews(reservation_id,class_rating,instructor_rating,comment,created_at) VALUES (2,5,5,?,?)',
                   ('Aula de demonstração: ótimo ritmo!',now.isoformat()))
