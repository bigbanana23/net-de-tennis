"""SQLite user store for capcomd.

  users    one row per Capcom ID (uid, 6 digits): handle, console id, registration data, W/L/D, ...
  results  every 710A match result (raw packet kept), newest last

The first open of a new database imports server/data/users.json if it exists (the old store).
Standalone:  python server/userdb.py [--db PATH] list | show UID | recount | import-json FILE
"""
import argparse, json, os, random, sqlite3, time

HERE = os.path.dirname(os.path.abspath(__file__))      # server/ in the repo, or wherever the release .py files are
DEFAULT_DB = os.path.join(HERE, 'data', 'capcom.db')
LEGACY_JSON = os.path.join(HERE, 'data', 'users.json')

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
    uid      TEXT PRIMARY KEY,
    handle   TEXT NOT NULL DEFAULT '',
    console  TEXT,
    mail     TEXT,
    phone    TEXT,
    profile  TEXT,
    wins     INTEGER NOT NULL DEFAULT 0,
    losses   INTEGER NOT NULL DEFAULT 0,
    draws    INTEGER NOT NULL DEFAULT 0,
    money    INTEGER NOT NULL DEFAULT 0,
    points   INTEGER NOT NULL DEFAULT 0,
    playtime INTEGER NOT NULL DEFAULT 0,
    created  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    uid     TEXT NOT NULL REFERENCES users(uid),
    t       TEXT NOT NULL,
    raw     TEXT NOT NULL,
    opp     TEXT,
    outcome TEXT
);
CREATE INDEX IF NOT EXISTS results_uid ON results(uid);
'''

FIELDS = ('handle', 'console', 'mail', 'phone', 'profile', 'wins', 'losses', 'draws', 'money',
          'points', 'playtime')


def now():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def outcome_of(raw):
    """710A: p0 3 = aborted (stats zeroed); p2/p3/p4 = this player's losses/wins/draws."""
    p = bytes.fromhex(raw) if isinstance(raw, str) else raw
    if len(p) < 5 or p[0] == 3:
        return None
    if p[3]:
        return 'win'
    if p[2]:
        return 'loss'
    if p[4]:
        return 'draw'
    return None


class Users:
    def __init__(self, path=DEFAULT_DB, legacy=LEGACY_JSON):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        fresh = not os.path.exists(path)
        self.path = path
        self.db = sqlite3.connect(path, isolation_level=None)   # autocommit; `with self.db` for txns
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript(SCHEMA)
        if fresh and legacy and os.path.exists(legacy):
            self.import_json(legacy)

    # -- users
    def new_uid(self):
        while True:
            uid = '%06d' % random.randint(100000, 999999)
            if not self.exists(uid):
                return uid

    def exists(self, uid):
        return self.db.execute('SELECT 1 FROM users WHERE uid=?', (uid,)).fetchone() is not None

    def get(self, uid):
        """The user's row as a dict; an unknown uid (e.g. a card registered elsewhere) is created."""
        self.db.execute('INSERT OR IGNORE INTO users(uid, created) VALUES(?, ?)', (uid, now()))
        return dict(self.db.execute('SELECT * FROM users WHERE uid=?', (uid,)).fetchone())

    def update(self, uid, **fields):
        bad = set(fields) - set(FIELDS)
        if bad:
            raise KeyError('unknown user fields: %s' % ', '.join(sorted(bad)))
        self.get(uid)
        cols = ', '.join('%s=?' % k for k in fields)
        self.db.execute('UPDATE users SET %s WHERE uid=?' % cols, (*fields.values(), uid))

    def count(self):
        return self.db.execute('SELECT COUNT(*) FROM users').fetchone()[0]

    def rank(self, uid):
        """1-based place by wins; ties share a place."""
        w = self.get(uid)['wins']
        return self.db.execute('SELECT COUNT(*) FROM users WHERE wins > ?', (w,)).fetchone()[0] + 1

    # -- results
    def add_result(self, uid, raw, opp=None):
        """Store a 710A result and count it; returns 'win' / 'loss' / 'draw' or None (aborted)."""
        raw = raw.hex() if isinstance(raw, (bytes, bytearray)) else raw
        oc = outcome_of(raw)
        col = {'win': 'wins', 'loss': 'losses', 'draw': 'draws'}.get(oc)
        self.get(uid)
        with self.db:
            self.db.execute('BEGIN')
            self.db.execute('INSERT INTO results(uid, t, raw, opp, outcome) VALUES(?,?,?,?,?)',
                            (uid, now(), raw, opp, oc))
            if col:
                self.db.execute('UPDATE users SET %s=%s+1 WHERE uid=?' % (col, col), (uid,))
        return oc

    def results(self, uid, limit=50):
        rows = self.db.execute('SELECT * FROM results WHERE uid=? ORDER BY id DESC LIMIT ?', (uid, limit))
        return [dict(r) for r in rows][::-1]

    def recount(self):
        """Recompute W/L/D from the stored results; returns {uid: (old, new)} for changed users."""
        changed = {}
        with self.db:
            self.db.execute('BEGIN')
            for r in self.db.execute('SELECT uid, wins, losses, draws FROM users').fetchall():
                n = {'win': 0, 'loss': 0, 'draw': 0}
                for (raw,) in self.db.execute('SELECT raw FROM results WHERE uid=?', (r['uid'],)):
                    oc = outcome_of(raw)
                    if oc:
                        n[oc] += 1
                new = (n['win'], n['loss'], n['draw'])
                old = (r['wins'], r['losses'], r['draws'])
                if new != old:
                    changed[r['uid']] = (old, new)
                    self.db.execute('UPDATE users SET wins=?, losses=?, draws=? WHERE uid=?',
                                    (*new, r['uid']))
        return changed

    # -- migration
    def import_json(self, path):
        data = json.load(open(path, encoding='utf-8'))
        with self.db:
            self.db.execute('BEGIN')
            for uid, u in data.items():
                self.db.execute('INSERT OR REPLACE INTO users(uid, created) VALUES(?, ?)',
                                (uid, u.get('created') or now()))
                vals = {k: u[k] for k in FIELDS if k in u}
                if vals:
                    cols = ', '.join('%s=?' % k for k in vals)
                    self.db.execute('UPDATE users SET %s WHERE uid=?' % cols, (*vals.values(), uid))
                for r in u.get('results', []):
                    self.db.execute('INSERT INTO results(uid, t, raw, opp, outcome) VALUES(?,?,?,?,?)',
                                    (uid, r.get('t') or now(), r['raw'], r.get('opp'), outcome_of(r['raw'])))
        return len(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--db', default=DEFAULT_DB)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('list')
    sub.add_parser('show').add_argument('uid')
    sub.add_parser('recount')
    sub.add_parser('import-json').add_argument('file')
    a = ap.parse_args()
    U = Users(a.db, legacy=None if a.cmd == 'import-json' else LEGACY_JSON)
    if a.cmd == 'list':
        for r in U.db.execute('SELECT uid, handle, wins, losses, draws, created FROM users ORDER BY created'):
            print('%s  %-12s %3d-%3d-%3d  %s' % tuple(r))
    elif a.cmd == 'show':
        if not U.exists(a.uid):
            raise SystemExit('no user %s' % a.uid)
        for k, v in U.get(a.uid).items():
            print('%-9s %s' % (k, v))
        for r in U.results(a.uid):
            print('  %s  %-5s opp %s  %s' % (r['t'], r['outcome'] or '-', r['opp'], r['raw']))
    elif a.cmd == 'recount':
        for uid, (old, new) in U.recount().items():
            print(uid, old, '->', new)
    elif a.cmd == 'import-json':
        print('imported %d users' % U.import_json(a.file))


if __name__ == '__main__':
    main()
