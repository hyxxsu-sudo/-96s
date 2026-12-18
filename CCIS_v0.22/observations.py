"""Journal committed input revisions. Many observations can share one immutable payload."""
import json
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS input_revisions(
 id INTEGER PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS revision_kind ON input_revisions(kind, id);
CREATE TABLE IF NOT EXISTS observations(
 id INTEGER PRIMARY KEY, recorded_at TEXT NOT NULL,
 dataset_revision INTEGER NOT NULL, config_revision INTEGER NOT NULL,
 engine_id TEXT NOT NULL
);
"""


def install(db):
    db.executescript(SCHEMA)
    db.execute('BEGIN IMMEDIATE')
    # Existing installations receive one baseline, at first observation only.
    for kind in ('dataset', 'config'):
        if not db.execute('SELECT 1 FROM input_revisions WHERE kind=? LIMIT 1', (kind,)).fetchone():
            db.execute('INSERT INTO input_revisions(kind,payload) SELECT k,v FROM kv WHERE k=?', (kind,))
    if not db.execute('SELECT 1 FROM observations LIMIT 1').fetchone():
        db.execute("""
            INSERT INTO observations(recorded_at,dataset_revision,config_revision,engine_id)
            SELECT ?,d.id,c.id,'v0.16' FROM input_revisions d,input_revisions c
            WHERE d.kind='dataset' AND c.kind='config'
        """, (datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),))
    for action in ('INSERT', 'UPDATE'):
        db.execute(f"""
            CREATE TRIGGER IF NOT EXISTS observe_{action.lower()} AFTER {action} ON kv
            WHEN NEW.k IN ('dataset','config') BEGIN
              INSERT INTO input_revisions(kind,payload) VALUES(NEW.k,NEW.v);
              INSERT INTO observations(recorded_at,dataset_revision,config_revision,engine_id)
              SELECT strftime('%Y-%m-%dT%H:%M:%fZ','now'),
                     max(CASE WHEN kind='dataset' THEN id END),
                     max(CASE WHEN kind='config' THEN id END),'v0.16'
              FROM input_revisions HAVING count(DISTINCT kind)=2;
            END
        """)


def list_recent(db, before=None):
    return [dict(row) for row in db.execute("""
        SELECT id,recorded_at,engine_id FROM observations
        WHERE (? IS NULL OR id < ?) ORDER BY id DESC LIMIT 100
    """, (before, before))]


def get(db, observation_id):
    row = db.execute("""
        SELECT o.id,o.recorded_at,o.engine_id,d.payload dataset,c.payload config
        FROM observations o JOIN input_revisions d ON d.id=o.dataset_revision
        JOIN input_revisions c ON c.id=o.config_revision WHERE o.id=?
    """, (observation_id,)).fetchone()
    if row:
        return {**dict(row), 'dataset': json.loads(row['dataset']), 'config': json.loads(row['config'])}
