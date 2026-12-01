"""
Dual-Mode Database Compatibility Layer (SQLite <-> PostgreSQL/Supabase).
Provides:
1. CompatRow: Mapping + positional tuple-style indexing (works like sqlite3.Row for psycopg2).
2. translate_sql_to_postgres(): Safe '?' -> '%s' placeholder and SQLite-to-PG dialect translation.
3. PooledPGConnection / CompatCursor: Thread-safe psycopg2 pool wrapper returning connections on close().
4. resolve_supabase_dsn(): Safe environment lookup without printing secrets.
"""

import os
import queue
import re
import threading
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


def load_project_env() -> None:
    """Loads environment variables from local .env if present without touching secrets directly."""
    try:
        from dotenv import load_dotenv
        here = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.abspath(os.path.join(here, "..", "..", ".env")),
            os.path.abspath(os.path.join(here, "..", ".env")),
            os.path.abspath(".env"),
        ]
        for path in candidates:
            if os.path.exists(path):
                load_dotenv(path, override=False)
                break
    except Exception:
        pass


def resolve_supabase_dsn() -> str:
    """Resolves PostgreSQL connection URI from environment variables."""
    load_project_env()
    url = (
        os.environ.get("DATABASE_URL")
        or os.environ.get("SUPABASE_DATABASE_URL")
        or ""
    ).strip()
    if url:
        return url

    supa_url = os.environ.get("SUPABASE_URL", "").strip()
    supa_pw = os.environ.get("SUPABASE_DB_PASSWORD", "").strip()
    if supa_url and supa_pw and "supabase.co" in supa_url:
        ref = supa_url.replace("https://", "").replace("http://", "").replace(".supabase.co", "").strip("/")
        return f"postgresql://postgres:{supa_pw}@db.{ref}.supabase.co:5432/postgres"
    return ""


class CompatRow:
    """Row wrapper supporting both positional row[0] and named row['col'] / dict(row)."""

    __slots__ = ("_cols", "_vals", "_map", "_lower_map")

    def __init__(self, cols: Sequence[str], vals: Sequence[Any]):
        self._cols = tuple(cols)
        self._vals = tuple(vals)
        self._map = dict(zip(self._cols, self._vals))
        self._lower_map = {str(k).lower(): v for k, v in zip(self._cols, self._vals)}

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, (int, slice)):
            return self._vals[key]
        if key in self._map:
            return self._map[key]
        lkey = str(key).lower()
        if lkey in self._lower_map:
            return self._lower_map[lkey]
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        if key in self._map:
            return self._map[key]
        return self._lower_map.get(str(key).lower(), default)

    def keys(self) -> List[str]:
        return list(self._cols)

    def items(self):
        return zip(self._cols, self._vals)

    def values(self):
        return self._vals

    def __iter__(self):
        return iter(self._vals)

    def __len__(self) -> int:
        return len(self._vals)

    def __contains__(self, key: object) -> bool:
        if isinstance(key, str):
            return key in self._map or key.lower() in self._lower_map
        return key in self._vals

    def __repr__(self) -> str:
        return f"CompatRow({self._map!r})"


_RE_INSERT_OR_IGNORE = re.compile(r"(?i)^\s*INSERT\s+OR\s+IGNORE\s+INTO\s+")


def translate_sql_to_postgres(sql: str) -> str:
    """Converts SQLite placeholders '?' and minor dialect clauses to PostgreSQL SQL safely."""
    transformed = sql.strip()
    append_conflict_nothing = False
    if _RE_INSERT_OR_IGNORE.match(transformed):
        transformed = _RE_INSERT_OR_IGNORE.sub("INSERT INTO ", transformed, count=1)
        if "ON CONFLICT" not in transformed.upper():
            append_conflict_nothing = True

    out: List[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(transformed)
    while i < n:
        ch = transformed[i]
        if ch == "'" and not in_dq:
            out.append(ch)
            if in_sq and i + 1 < n and transformed[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_sq = not in_sq
        elif ch == '"' and not in_sq:
            in_dq = not in_dq
            out.append(ch)
        elif ch == "?" and not in_sq and not in_dq:
            out.append("%s")
        else:
            out.append(ch)
        i += 1

    result = "".join(out)
    if append_conflict_nothing:
        result = result.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
    return result


class CompatCursor:
    """psycopg2 cursor wrapper normalizing '?' placeholders and CompatRow output."""

    def __init__(self, raw_cursor: Any):
        self._cur = raw_cursor
        self._cols: Tuple[str, ...] = ()
        self.lastrowid: Optional[int] = None

    @property
    def description(self):
        return self._cur.description

    @property
    def rowcount(self) -> int:
        return self._cur.rowcount

    def _sync_cols(self) -> None:
        desc = self._cur.description
        self._cols = tuple(d[0] for d in desc) if desc else ()

    def execute(self, sql: str, params: Sequence[Any] = ()) -> "CompatCursor":
        pg_sql = translate_sql_to_postgres(sql)
        if params is None or params == ():
            self._cur.execute(pg_sql)
        else:
            self._cur.execute(pg_sql, tuple(params))
        self._sync_cols()
        return self

    def executemany(self, sql: str, seq_of_params: Iterable[Sequence[Any]]) -> "CompatCursor":
        from psycopg2.extras import execute_batch

        rows = [tuple(p) for p in seq_of_params]
        if not rows:
            return self
        pg_sql = translate_sql_to_postgres(sql)
        execute_batch(self._cur, pg_sql, rows, page_size=200)
        self._sync_cols()
        return self

    def fetchone(self) -> Optional[CompatRow]:
        row = self._cur.fetchone()
        if row is None:
            return None
        return CompatRow(self._cols, row)

    def fetchall(self) -> List[CompatRow]:
        rows = self._cur.fetchall()
        return [CompatRow(self._cols, r) for r in rows]

    def close(self) -> None:
        self._cur.close()


class PooledPGConnection:
    """Pooled PostgreSQL connection whose close() rolls back uncommitted work and returns to pool."""

    def __init__(self, pool: Any, raw_conn: Any):
        self._pool = pool
        self._conn = raw_conn
        self._returned = False

    def cursor(self) -> CompatCursor:
        return CompatCursor(self._conn.cursor())

    def execute(self, sql: str, params: Sequence[Any] = ()) -> CompatCursor:
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def commit(self) -> None:
        if not self._conn.autocommit:
            self._conn.commit()

    def rollback(self) -> None:
        if not self._conn.autocommit:
            self._conn.rollback()

    def close(self) -> None:
        if self._returned:
            return
        self._returned = True
        try:
            if not self._conn.closed:
                if not self._conn.autocommit:
                    self._conn.rollback()
                    self._conn.autocommit = True
            self._pool.putconn(self._conn)
        except Exception:
            try:
                self._pool.putconn(self._conn, close=True)
            except Exception:
                pass


class PGPoolManager:
    """Thread-safe LifoQueue PostgreSQL pool where TLS handshakes never block peer connections."""

    def __init__(self, dsn: str):
        import psycopg2

        self._psycopg2 = psycopg2
        self._dsn = dsn
        self._is_vercel = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
        self._max_conns = 8 if self._is_vercel else 12
        self._idle: "queue.LifoQueue[Any]" = queue.LifoQueue()
        self._slots = threading.BoundedSemaphore(self._max_conns)
        self._closed = False

        if self._slots.acquire(blocking=False):
            try:
                self._idle.put(self._open_raw_conn())
            except Exception:
                self._slots.release()
                raise
        if not self._is_vercel:
            threading.Thread(target=self._prewarm_connections, args=(4,), daemon=True).start()

    def _open_raw_conn(self):
        conn = self._psycopg2.connect(
            dsn=self._dsn,
            connect_timeout=8,
            keepalives=1,
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=5,
        )
        # Keep pooled connections in autocommit mode to avoid hidden BEGIN + ROLLBACK round-trips per read
        conn.autocommit = True
        return conn

    def _prewarm_connections(self, count: int) -> None:
        from concurrent.futures import ThreadPoolExecutor

        def _warm_one(_idx: int) -> None:
            if self._closed:
                return
            if not self._slots.acquire(blocking=False):
                return
            try:
                conn = self._open_raw_conn()
                if self._closed:
                    try:
                        conn.close()
                    except Exception:
                        pass
                    self._slots.release()
                else:
                    self._idle.put(conn)
            except Exception:
                self._slots.release()

        with ThreadPoolExecutor(max_workers=count) as pool:
            list(pool.map(_warm_one, range(count)))

    def _discard_conn(self, raw_conn: Any) -> None:
        try:
            raw_conn.close()
        except Exception:
            pass
        finally:
            try:
                self._slots.release()
            except ValueError:
                pass

    def _is_conn_alive(self, raw_conn: Any) -> bool:
        if raw_conn is None or getattr(raw_conn, "closed", 0) != 0:
            return False
        try:
            _ = raw_conn.isolation_level
            return True
        except Exception:
            return False

    def putconn(self, raw_conn: Any, close: bool = False) -> None:
        if close or self._closed or getattr(raw_conn, "closed", 0) != 0:
            self._discard_conn(raw_conn)
            return
        self._idle.put(raw_conn)

    def acquire(self) -> PooledPGConnection:
        while True:
            try:
                cand = self._idle.get_nowait()
                if self._is_conn_alive(cand):
                    return PooledPGConnection(self, cand)
                self._discard_conn(cand)
                continue
            except queue.Empty:
                pass

            if self._slots.acquire(blocking=False):
                try:
                    raw_conn = self._open_raw_conn()
                    return PooledPGConnection(self, raw_conn)
                except Exception:
                    self._slots.release()
                    raise

            # Pool at max_conns capacity: wait for an active connection to return
            cand = self._idle.get(timeout=10.0)
            if self._is_conn_alive(cand):
                return PooledPGConnection(self, cand)
            self._discard_conn(cand)

    def close_all(self) -> None:
        self._closed = True
        while True:
            try:
                conn = self._idle.get_nowait()
            except queue.Empty:
                break
            self._discard_conn(conn)
