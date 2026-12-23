"""Synthetic lab only. No Supabase or HTTP integration."""
import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import ipaddress

OPERATIONS = {'read', 'update', 'delete', 'export'}
REASONS = {'support', 'rights_request', 'security_review'}
ACTORS = {'fixture_admin_a', 'fixture_admin_b'}

class AuditUnavailable(RuntimeError):
    pass

class UncertainOutcome(RuntimeError):
    pass

@dataclass(frozen=True)
class TrustedFixtureContext:
    # This is injected by the lab, NOT authentication for a real caller.
    actor: str
    source: str

class AuditSink:
    """Separate local file for the lab; not tamper-proof against the file owner."""
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    time_utc TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    source TEXT NOT NULL,
                    subject_id INTEGER NOT NULL,
                    operation TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    phase TEXT NOT NULL CHECK(phase IN ('started','finished')),
                    outcome TEXT NOT NULL CHECK(outcome IN ('pending','success','not_found','uncertain')),
                    UNIQUE(request_id, phase),
                    CHECK((phase='started' AND outcome='pending') OR
                          (phase='finished' AND outcome<>'pending'))
                );
                -- Reject conflict replacement even on a connection with recursive
                -- triggers disabled. A file owner can still drop these controls.
                CREATE TRIGGER IF NOT EXISTS reject_conflicting_insert BEFORE INSERT ON events
                WHEN EXISTS (SELECT 1 FROM events AS e
                    WHERE e.seq=NEW.seq OR
                    (e.request_id=NEW.request_id AND e.phase=NEW.phase))
                BEGIN SELECT RAISE(ABORT,'conflicting event'); END;
                CREATE TRIGGER IF NOT EXISTS require_matching_start BEFORE INSERT ON events
                WHEN NEW.phase='finished' AND NOT EXISTS (
                    SELECT 1 FROM events AS e WHERE e.request_id=NEW.request_id
                    AND e.phase='started' AND e.actor=NEW.actor AND e.source=NEW.source
                    AND e.subject_id=NEW.subject_id AND e.operation=NEW.operation
                    AND e.reason=NEW.reason)
                BEGIN SELECT RAISE(ABORT,'missing or mismatched start'); END;
                CREATE TRIGGER IF NOT EXISTS reject_update BEFORE UPDATE ON events
                BEGIN SELECT RAISE(ABORT,'append-only'); END;
                CREATE TRIGGER IF NOT EXISTS reject_delete BEFORE DELETE ON events
                BEGIN SELECT RAISE(ABORT,'append-only'); END;
            """)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute('PRAGMA synchronous=FULL')
        db.execute('PRAGMA recursive_triggers=ON')
        return db

    def append(self, request_id, ctx, subject, operation, reason, phase, outcome):
        with closing(self.connect()) as db, db:
            db.execute("""INSERT INTO events
                (request_id,time_utc,actor,source,subject_id,operation,reason,phase,outcome)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (request_id, datetime.now(timezone.utc).isoformat(), ctx.actor,
                 ctx.source, subject, operation, reason, phase, outcome))

    def pending(self):
        with closing(self.connect()) as db:
            return db.execute("""SELECT request_id FROM events AS e
                WHERE phase='started' AND NOT EXISTS
                  (SELECT 1 FROM events AS f WHERE f.request_id=e.request_id
                   AND f.phase='finished') ORDER BY seq""").fetchall()

def execute(sink, backend, ctx, subject, operation, reason, new_label=None):
    if not isinstance(ctx, TrustedFixtureContext) or ctx.actor not in ACTORS:
        raise PermissionError('fixture operator required')
    ipaddress.ip_address(ctx.source)
    if type(subject) is not int or subject <= 0 or subject > 2147483647:
        raise ValueError('invalid fixture subject')
    if operation not in OPERATIONS or reason not in REASONS:
        raise ValueError('invalid fixture operation/reason')
    if operation == 'update':
        if not isinstance(new_label, str) or not new_label or len(new_label)>100:
            raise ValueError('invalid fixture label')
    elif new_label is not None:
        raise ValueError('unexpected label')
    request_id = str(uuid.uuid4())
    def record(phase, outcome):
        sink.append(request_id, ctx, subject, operation, reason, phase, outcome)
    try:
        record('started','pending')
    except Exception:
        raise AuditUnavailable('audit start unavailable; operation not attempted') from None
    try:
        # Backend is trusted server code. It must return only after its transaction
        # commits. Do not expose an arbitrary SQL or transaction API to callers.
        result = backend(ctx, subject, operation, reason, new_label)
    except Exception:
        try:
            record('finished','uncertain')
        except Exception:
            pass # started record remains for reconciliation
        raise UncertainOutcome('operation outcome uncertain; reconcile, do not retry') from None
    try:
        record('finished','not_found' if result is None else 'success')
    except Exception:
        # The DB may already be committed. Withhold results; never claim rollback.
        raise UncertainOutcome('result record unavailable; reconcile, do not retry') from None
    return result
