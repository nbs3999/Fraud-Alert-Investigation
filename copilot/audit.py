"""Layer 3/8: event log + review table (SQLite). Every tool call and decision is an event."""
import sqlite3, json, time, threading, os, uuid

class Audit:
    def __init__(self, path=":memory:"):
        if path != ":memory:": os.makedirs(os.path.dirname(path), exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.db.execute("create table if not exists events(id integer primary key autoincrement, ts real, run_id text, alert_id text, type text, payload text)")
        self.db.execute("create table if not exists reviews(alert_id text primary key, brief text, created_ts real, status text, decision text, analyst text, reason text, decided_ts real)")
        self.run_id = uuid.uuid4().hex[:8]

    def log(self, type, alert_id=None, **payload):
        with self.lock:
            self.db.execute("insert into events(ts,run_id,alert_id,type,payload) values(?,?,?,?,?)",
                            (time.time(), self.run_id, alert_id, type, json.dumps(payload, default=str)))
            self.db.commit()

    def events(self, alert_id=None, type=None):
        q, a = "select ts,alert_id,type,payload from events where 1=1", []
        if alert_id: q += " and alert_id=?"; a.append(alert_id)
        if type: q += " and type=?"; a.append(type)
        with self.lock:
            rows = self.db.execute(q + " order by id", a).fetchall()
        return [{"ts": r[0], "alert_id": r[1], "type": r[2], **json.loads(r[3])} for r in rows]

    def counts(self):
        with self.lock:
            return dict(self.db.execute("select type,count(*) from events group by type").fetchall())
