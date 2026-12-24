"""Local financial ledger. Unknown outcomes retain their full reservation."""
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .errors import AIError
from .diagnostics import sanitize
from .pricing import NANOS_PER_USD


@dataclass(frozen=True)
class Ceilings:
    cumulative: int = 3 * NANOS_PER_USD
    live_test: int = NANOS_PER_USD // 4
    key_monthly: int = NANOS_PER_USD
    project_monthly: int = 4 * NANOS_PER_USD
    cinematic_upgrade: int = NANOS_PER_USD // 10

    def __post_init__(self):
        maxima = (3 * NANOS_PER_USD, NANOS_PER_USD // 4, NANOS_PER_USD, 4 * NANOS_PER_USD,
                  NANOS_PER_USD // 10)
        if any(type(v) is not int or not 0 <= v <= m for v, m in zip(self.__dict__.values(), maxima)):
            raise ValueError("Financial ceilings may only be reduced")


class Ledger:
    def __init__(self, path: Path, ceilings=Ceilings(), clock=lambda: datetime.now(timezone.utc),
                 phase_budget=None, additional_phase_budgets=()):
        self.path, self.ceilings, self.clock = Path(path), ceilings, clock
        self.phase_budget = phase_budget
        self.phase_budgets = ((phase_budget,) if phase_budget is not None else ()) + tuple(additional_phase_budgets)
        for prefixes, limit in self.phase_budgets:
            if (not prefixes or any(not isinstance(p, str) or not p for p in prefixes)
                    or type(limit) is not int or not 0 < limit <= 20_000_000):
                raise ValueError("Invalid phase budget")
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.path.is_symlink():
            raise AIError("ledger_unavailable")
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            if not self.path.is_file():
                raise AIError("ledger_unavailable") from None
        else:
            os.close(fd)
        try:
            with closing(self.connect()) as db, db:
                db.execute("""CREATE TABLE IF NOT EXISTS reservations (
                    id TEXT PRIMARY KEY, month TEXT NOT NULL, scope TEXT NOT NULL,
                    model TEXT NOT NULL, approval_id TEXT NOT NULL, status TEXT NOT NULL,
                    reserved INTEGER NOT NULL, cost INTEGER, input_tokens INTEGER,
                    cached_tokens INTEGER, write_tokens INTEGER, output_tokens INTEGER,
                    reasoning_tokens INTEGER, provider_status INTEGER, provider_error_type TEXT,
                    provider_error_code TEXT, sdk_exception_category TEXT, provider_request_id TEXT)""")
                # Add nullable diagnostic columns to ledgers created by earlier versions.
                columns = {row[1] for row in db.execute("PRAGMA table_info(reservations)")}
                for name, kind in (("provider_status", "INTEGER"),
                                   ("provider_error_type", "TEXT"),
                                   ("provider_error_code", "TEXT"),
                                   ("sdk_exception_category", "TEXT"),
                                   ("provider_request_id", "TEXT")):
                    if name not in columns:
                        db.execute(f"ALTER TABLE reservations ADD COLUMN {name} {kind}")
                db.execute("CREATE TABLE IF NOT EXISTS controls (id INTEGER PRIMARY KEY, frozen INTEGER NOT NULL)")
                db.execute("INSERT OR IGNORE INTO controls VALUES (1, 0)")
                db.execute("CREATE UNIQUE INDEX IF NOT EXISTS approval_once ON reservations(approval_id)")
        except sqlite3.Error:
            raise AIError("ledger_unavailable") from None

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def reserve(self, amount, model, authorization):
        if type(amount) is not int or amount <= 0:
            raise AIError("invalid_reservation")
        month = self.clock().astimezone(timezone.utc).strftime("%Y-%m")
        token = uuid4().hex
        try:
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("SELECT frozen FROM controls WHERE id=1").fetchone()[0]:
                    raise AIError("ledger_frozen")
                if db.execute("SELECT 1 FROM reservations WHERE approval_id=?", (authorization.approval_id,)).fetchone():
                    raise AIError("approval_already_used")
                if amount > authorization.max_request_nanos:
                    raise AIError("approval_limit_exceeded")
                rows = db.execute("""SELECT month, scope, CASE WHEN status='settled' THEN cost ELSE reserved END
                    FROM reservations WHERE status IN ('reserved','uncertain','settled')""").fetchall()
                if self.phase_budgets:
                    phase_rows = db.execute("""SELECT approval_id, CASE WHEN status='settled' THEN cost ELSE reserved END
                        FROM reservations WHERE status IN ('reserved','uncertain','settled')""").fetchall()
                    for prefixes, limit in self.phase_budgets:
                        if sum(n for key, n in phase_rows if key.startswith(tuple(prefixes))) + amount > limit:
                            raise AIError("budget_exhausted")
                total = sum(r[2] for r in rows)
                live = sum(r[2] for r in rows if r[1] == "live_test")
                cinematic = sum(r[2] for r in rows if r[1] == "cinematic_upgrade")
                monthly = sum(r[2] for r in rows if r[0] == month)
                c = self.ceilings
                if (total + amount > c.cumulative or monthly + amount > min(c.key_monthly, c.project_monthly)
                        or (authorization.scope == "live_test" and live + amount > c.live_test)
                        or (authorization.scope == "cinematic_upgrade" and cinematic + amount > c.cinematic_upgrade)):
                    raise AIError("budget_exhausted")
                db.execute("INSERT INTO reservations (id,month,scope,model,approval_id,status,reserved) "
                           "VALUES (?,?,?,?,?,'reserved',?)",
                           (token, month, authorization.scope, model, authorization.approval_id, amount))
        except sqlite3.Error:
            raise AIError("ledger_unavailable") from None
        return token

    def uncertain(self, token, diagnostics=None):
        self._transition(token, "uncertain", diagnostics)

    def release(self, token, diagnostics=None):
        # Only for confirmed non-billable rejection, never a timeout.
        self._transition(token, "released", diagnostics)

    def _transition(self, token, status, diagnostics=None):
        diagnostics = sanitize(diagnostics)
        try:
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                n = db.execute("""UPDATE reservations SET status=?,provider_status=?,provider_error_type=?,
                    provider_error_code=?,sdk_exception_category=?,provider_request_id=?
                    WHERE id=? AND status='reserved'""",
                               (status, diagnostics.get("provider_status"), diagnostics.get("provider_error_type"),
                                diagnostics.get("provider_error_code"), diagnostics.get("sdk_exception_category"),
                                diagnostics.get("provider_request_id"), token)).rowcount
                if n != 1:
                    raise AIError("ledger_state_invalid")
        except sqlite3.Error:
            raise AIError("ledger_unavailable") from None

    def settle(self, token, usage, cost, force_freeze=False):
        if type(cost) is not int or cost < 0:
            raise AIError("invalid_usage")
        try:
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT reserved FROM reservations WHERE id=? AND status IN ('reserved','uncertain')",
                                 (token,)).fetchone()
                if row is None:
                    raise AIError("ledger_state_invalid")
                db.execute("""UPDATE reservations SET status='settled',cost=?,input_tokens=?,cached_tokens=?,
                    write_tokens=?,output_tokens=?,reasoning_tokens=? WHERE id=?""",
                           (cost, usage.input_tokens, usage.cached_tokens, usage.cache_write_tokens,
                            usage.output_tokens, usage.reasoning_tokens, token))
                if cost > row[0] or force_freeze:
                    db.execute("UPDATE controls SET frozen=1 WHERE id=1")
        except sqlite3.Error:
            raise AIError("ledger_unavailable") from None
