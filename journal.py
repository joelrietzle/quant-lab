"""Single-writer SQLite journal for offline disclosure replay."""

import hashlib
import json
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pack(x):
    return json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(x):
    return hashlib.sha256(pack(x).encode()).hexdigest()


class Store:
    def __init__(self, path, now, create=False):
        self.path = Path(path)
        self.seal = self.path.with_name(self.path.name + ".anchor")
        require(type(now) is int and 0 <= now < 2**63, "invalid clock")
        require(
            create or (self.path.is_file() and self.seal.is_file()),
            "missing journal or anchor",
        )
        require(
            not create or not (self.path.exists() or self.seal.exists()),
            "already initialized",
        )
        self.c = sqlite3.connect(path, timeout=3)
        try:
            self.c.execute("pragma synchronous=FULL")
            if create:
                self.c.execute(
                    "create table events(n integer primary key,id text unique,t integer,body text,link text)"
                )
                for op in ("delete", "update"):
                    self.c.execute(
                        f"create trigger no_{op} before {op} on events begin select raise(abort,'immutable'); end"
                    )
            self.n, self.last, self.tip, self.rows = 0, 0, "0" * 64, {}
            anchor = [0, self.tip] if create else json.loads(self.seal.read_bytes())
            for i, key, t, body, h in self.c.execute("select * from events order by n"):
                require(
                    i == self.n + 1
                    and self.last <= t <= now
                    and h == digest([i, key, t, body, self.tip]),
                    "broken journal or clock",
                )
                self.rows[key] = (t, json.loads(body))
                self.n, self.last, self.tip = i, t, h
            require(
                create or anchor == [self.n, self.tip],
                "stale or split journal",
            )
            if create:
                self.add("origin", now, {"mode": "research-only", "version": 1})
                self.commit()
            require("origin" in self.rows, "missing origin")
        except BaseException:
            self.c.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def as_of(self, cutoff):
        require(type(cutoff) is int and 0 <= cutoff < 2**63, "invalid cutoff")
        return [
            json.loads(body)
            for (body,) in self.c.execute(
                "select body from events where id != 'origin' and t<=? order by n",
                (cutoff,),
            )
        ]

    @contextmanager
    def batch(self):
        """One writer, one commit. A rejected row must not leak a partial view."""
        require(not self.c.in_transaction, "nested transaction")
        saved = self.n, self.last, self.tip, self.rows.copy()
        self.c.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.c.commit()
        except BaseException:
            self.c.rollback()
            self.n, self.last, self.tip, self.rows = saved
            raise
        # A separate filesystem write cannot be atomic with SQLite. On failure
        # the caller must stop; reopening with a stale anchor rejects the file.
        atomic(self.seal, pack([self.n, self.tip]))

    def add(self, key, t, value):
        require(type(key) is str and bool(key), "invalid event id")
        require(type(t) is int and 0 <= t < 2**63, "invalid timestamp")
        raw = pack(value)
        if key in self.rows:
            time, old = self.rows[key]
            require(time == t and pack(old) == raw, "changed immutable data")
            return False
        require(t >= self.last, "clock reversal")
        i = self.n + 1
        h = digest([i, key, t, raw, self.tip])
        self.c.execute("insert into events values (?,?,?,?,?)", (i, key, t, raw, h))
        self.n, self.last, self.tip = i, t, h
        self.rows[key] = (t, json.loads(raw))
        return True

    def commit(self):
        self.c.commit()
        atomic(self.seal, pack([self.n, self.tip]))

    def close(self):
        self.c.close()


def atomic(p, s):
    with tempfile.NamedTemporaryFile(mode="w", dir=p.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(s)
            out.close()
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)
