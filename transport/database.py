import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


class Database:
    """Opens SQLite connections and creates the tables."""

    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        # isolation_level=None -> autocommit; we open transactions ourselves
        # with BEGIN IMMEDIATE where several statements must succeed together.
        conn = sqlite3.connect(self.path, timeout=15, isolation_level=None,
                               check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        return conn

    def initialise(self):
        with closing(self.connect()) as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))

    def is_empty(self) -> bool:
        with closing(self.connect()) as conn:
            return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


@contextmanager
def transaction(conn: sqlite3.Connection):
    """BEGIN IMMEDIATE ... COMMIT, or ROLLBACK on error.

    If a transaction is already open on this connection we just join it,
    so service methods can call each other without worrying about nesting.
    """
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")
