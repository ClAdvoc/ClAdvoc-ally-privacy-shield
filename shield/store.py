from contextlib import contextmanager
import hashlib, hmac, os, secrets, sqlite3, stat, time, uuid
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

class Missing(Exception): pass
class Capacity(Exception): pass

class Store:
    def __init__(self, directory: Path):
        self.root = Path(directory).expanduser().resolve()
        self.db = self.root / 'vault.sqlite3'
        self.keys = self.root / 'vault.key'

    def initialize(self):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._private(self.root)
        if not self.keys.exists():
            if self.db.exists():
                raise RuntimeError('Missing key for existing database')
            fd = os.open(self.keys, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as f:
                f.write(secrets.token_bytes(64)); f.flush(); os.fsync(f.fileno())
        self._private(self.keys)
        if not self.db.exists():
            fd = os.open(self.db, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        self._private(self.db)
        self._read_keys()
        with self.tx() as c:
            version = c.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1): raise RuntimeError('Unsupported database version')
            c.executescript(Path(__file__).with_name('schema.sql').read_text())

    @staticmethod
    def _private(path):
        # POSIX permission check. Windows support requires independent ACL review.
        if path.is_symlink() or (os.name == 'posix' and (stat.S_IMODE(path.stat().st_mode) & 0o077 or path.stat().st_uid != os.getuid())):
            raise RuntimeError('Vault path must be owned by current user and private')

    def _read_keys(self):
        self._private(self.keys)
        data = self.keys.read_bytes()
        if len(data) != 64: raise RuntimeError('Invalid vault key')
        return data[:32], data[32:]

    @contextmanager
    def tx(self):
        self._private(self.db)
        c = sqlite3.connect(self.db, timeout=5, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('PRAGMA secure_delete=ON')
            c.execute('BEGIN IMMEDIATE')
            yield c
            c.commit()
        except BaseException:
            c.rollback(); raise
        finally:
            c.close()

    @staticmethod
    def now(): return int(time.time())
    @staticmethod
    def uid(): return str(uuid.uuid4())
    @staticmethod
    def digest(s): return hashlib.sha256(s.encode()).digest()
    def seal(self, value, *scope):
        key, _ = self._read_keys(); nonce = secrets.token_bytes(12)
        return nonce + AESGCM(key).encrypt(nonce, value.encode(), '|'.join(scope).encode())
    def unseal(self, value, *scope):
        key, _ = self._read_keys()
        return AESGCM(key).decrypt(value[:12], value[12:], '|'.join(scope).encode()).decode()
    def fingerprint(self, value, *scope):
        _, key = self._read_keys()
        return hmac.digest(key, ('|'.join(scope)+'\0'+value).encode(), 'sha256')

    def add_user(self):
        user, token = self.uid(), secrets.token_urlsafe(32)
        with self.tx() as c:
            c.execute('INSERT INTO principals(id,token_hash,created_at) VALUES(?,?,?)', (user,self.digest(token),self.now()))
        return user, token

    def revoke(self,user):
        with self.tx() as c:
            if not c.execute('UPDATE principals SET revoked=1 WHERE id=?',(user,)).rowcount: raise Missing()
            c.execute('DELETE FROM cases WHERE owner_id=?',(user,))
            c.execute('DELETE FROM events WHERE owner_id=?',(user,))

    def authenticate(self, token):
        if not 40 <= len(token) <= 100: return None
        with self.tx() as c:
            row = c.execute('SELECT id FROM principals WHERE token_hash=? AND revoked=0',(self.digest(token),)).fetchone()
        return row['id'] if row else None

    def active(self,c,owner):
        if not c.execute('SELECT 1 FROM principals WHERE id=? AND revoked=0',(owner,)).fetchone(): raise Missing()

    def case(self,c,owner,case_id):
        self.active(c,owner)
        row = c.execute('SELECT * FROM cases WHERE id=? AND owner_id=? AND expires_at>?',(case_id,owner,self.now())).fetchone()
        if not row: raise Missing()
        return row

    def purge(self):
        with self.tx() as c:
            r=c.execute('DELETE FROM reviews WHERE expires_at<=?',(self.now(),)).rowcount
            n=c.execute('DELETE FROM cases WHERE expires_at<=?',(self.now(),)).rowcount
        return n,r

    def event(self,c,owner,case_id,event,count=0):
        c.execute('INSERT INTO events(owner_id,case_id,event,count,created_at) VALUES(?,?,?,?,?)',(owner,case_id,event,count,self.now()))
        c.execute('DELETE FROM events WHERE owner_id=? AND id NOT IN (SELECT id FROM events WHERE owner_id=? ORDER BY id DESC LIMIT 5000)',(owner,owner))

    def mapping(self,c,owner,case_id,kind,value):
        fp=self.fingerprint(value,owner,case_id,kind)
        row=c.execute('SELECT token FROM mappings WHERE owner_id=? AND case_id=? AND kind=? AND fingerprint=?',(owner,case_id,kind,fp)).fetchone()
        if row: return row['token']
        if c.execute('SELECT count(*) FROM mappings WHERE case_id=?',(case_id,)).fetchone()[0]>=1000: raise Capacity()
        token=f'[[ALLY_{kind}_{secrets.token_hex(16)}]]'
        sealed=self.seal(value,'mapping',owner,case_id,token,kind)
        c.execute('INSERT INTO mappings VALUES(?,?,?,?,?,?,?)',(token,case_id,owner,kind,fp,sealed,self.now()))
        return token

    def known(self,c,owner,case_id):
        rows=c.execute('SELECT token,kind,sealed FROM mappings WHERE owner_id=? AND case_id=?',(owner,case_id)).fetchall()
        return [(r['kind'],self.unseal(r['sealed'],'mapping',owner,case_id,r['token'],r['kind'])) for r in rows]

    def resolve(self,c,owner,case_id,token):
        row=c.execute('SELECT kind,sealed FROM mappings WHERE owner_id=? AND case_id=? AND token=?',(owner,case_id,token)).fetchone()
        if not row: raise Missing()
        return self.unseal(row['sealed'],'mapping',owner,case_id,token,row['kind'])
