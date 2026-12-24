"""Claims, refunds and an audit trail in SQLite. The database itself allows one refund per payment."""
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
  id INTEGER PRIMARY KEY, payment_id TEXT NOT NULL, contact TEXT NOT NULL, email TEXT NOT NULL,  -- scrambled, see gate.py
 
  amount_paise INTEGER NOT NULL, message TEXT NOT NULL, hash_a TEXT NOT NULL, hash_b TEXT NOT NULL,
  two_view TEXT NOT NULL, auto INTEGER NOT NULL, status TEXT NOT NULL, reasons TEXT NOT NULL,
  refund_id TEXT, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS refunds (payment_id TEXT PRIMARY KEY, claim_id INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS retakes (payment_id TEXT NOT NULL, at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS events (claim_id INTEGER NOT NULL, at REAL NOT NULL, what TEXT NOT NULL);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.executescript(SCHEMA)
        # stopped halfway through a refund: a person must look, and may safely retry
        for row in self.run("SELECT id FROM claims WHERE status='REFUNDING'").fetchall():
            self.finish(row["id"], "REFUND_FAILED", what="app restarted during the refund")

    def close(self):
        self.db.close()

    def run(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args)

    def log(self, claim_id, what):
        self.run("INSERT INTO events VALUES (?,?,?)", claim_id, time.time(), what)

    def add(self, **claim):
        claim["created"] = time.time()
        marks = ",".join("?" * len(claim))
        return self.run(f"INSERT INTO claims({','.join(claim)}) VALUES ({marks})", *claim.values()).lastrowid

    def retakes(self, payment_id):
        return self.run("SELECT COUNT(*) FROM retakes WHERE payment_id=?", payment_id).fetchone()[0]

    def add_retake(self, payment_id):
        self.run("INSERT INTO retakes VALUES (?,?)", payment_id, time.time())

    def hashes(self):
        return [int(h, 16) for row in self.run("SELECT hash_a, hash_b FROM claims").fetchall() for h in row]

    def had_auto_refund(self, contact, email):
        """Same phone OR same email, so changing only one of them does not help."""
        return self.run("SELECT 1 FROM claims WHERE auto=1 AND created>? AND "
                        "((contact<>'' AND contact=?) OR (email<>'' AND email=?))",
                        time.time() - 30 * 86400, contact, email).fetchone() is not None

    def refunded(self, payment_id):
        return self.run("SELECT 1 FROM refunds WHERE payment_id=?", payment_id).fetchone() is not None

    def reserve_refund(self, payment_id, claim_id):
        """True only for the first claim on a payment."""
        try:
            self.run("INSERT INTO refunds VALUES (?,?)", payment_id, claim_id)
            return True
        except sqlite3.IntegrityError:
            return self.run("SELECT claim_id FROM refunds WHERE payment_id=?", payment_id).fetchone()[0] == claim_id

    def move(self, claim_id, old, new):
        """Compare-and-set, so two reviewers cannot both act on one claim."""
        return self.run("UPDATE claims SET status=? WHERE id=? AND status=?", new, claim_id, old).rowcount == 1

    def finish(self, claim_id, status, refund_id=None, what=""):
        self.run("UPDATE claims SET status=?, refund_id=COALESCE(?, refund_id) WHERE id=?", status, refund_id, claim_id)
        self.log(claim_id, what or status)

    def get(self, claim_id):
        row = self.run("SELECT * FROM claims WHERE id=?", claim_id).fetchone()
        return dict(row) if row else None

    def events(self, claim_id):
        return [dict(e) for e in self.run("SELECT at, what FROM events WHERE claim_id=? ORDER BY rowid", claim_id)]

    def all(self):
        claims = [dict(r) for r in self.run("SELECT * FROM claims ORDER BY id DESC").fetchall()]
        for c in claims:
            c["events"] = self.events(c["id"])
        return claims

    def clear(self):
        for table in ("claims", "refunds", "events", "retakes"):
            self.run(f"DELETE FROM {table}")
