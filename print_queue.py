"""Durable local print queue. A submitted job has reached the Windows spooler."""
import contextlib
import hashlib
import importlib
import json
import logging
import os
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from printer_config import config_path, printer_for, printer_override

logger = logging.getLogger(__name__)
HANDLERS = {
    "bar": ("print_bar", "print_order_bar"),
    "kitchen": ("print_kitchen", "print_order_kitchen"),
    "bill": ("print_bill", "print_order_bill"),
    "report": ("print_dashboard", "print_dashboard_summary"),
}


def queue_path():
    return config_path().parent / "print-queue.sqlite3"


class QueueConflict(ValueError):
    pass


class PrintQueue:
    def __init__(self, path=None):
        self.path = Path(path) if path else queue_path()
        self.stop_event = threading.Event()
        self.wake = threading.Event()
        self.guard = threading.Lock()
        self.active = set()
        self.pool = None
        self.thread = None
        self.lock_file = None

    @contextlib.contextmanager
    def db(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def start(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Only one agent may recover and consume this database.
        self.lock_file = open(str(self.path) + ".lock", "a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.lock_file.seek(0)
                if not self.lock_file.read(1):
                    self.lock_file.write(b"0")
                    self.lock_file.flush()
                self.lock_file.seek(0)
                msvcrt.locking(self.lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.db() as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                    job_key TEXT PRIMARY KEY, role TEXT NOT NULL, printer TEXT NOT NULL,
                    payload TEXT NOT NULL, digest TEXT NOT NULL, status TEXT NOT NULL,
                    error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""")
                db.execute("CREATE INDEX IF NOT EXISTS jobs_status ON jobs(status, created_at)")
                db.execute("""UPDATE jobs SET status='uncertain', error='Agent stopped during printing',
                           updated_at=CURRENT_TIMESTAMP WHERE status='printing'""")
            self.stop_event.clear()
            self.pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="print")
            self.thread = threading.Thread(target=self._schedule, name="print-scheduler", daemon=True)
            self.thread.start()
        except BaseException:
            self.lock_file.close()
            self.lock_file = None
            raise

    def stop(self):
        self.stop_event.set()
        self.wake.set()
        if self.thread:
            self.thread.join()
        if self.pool:
            self.pool.shutdown(wait=True)
        if self.lock_file:
            self.lock_file.close()
            self.lock_file = None

    def enqueue(self, role, payload, job_key=None):
        if role not in HANDLERS:
            raise ValueError("Tipo de impressão inválido")
        key = job_key or f"legacy:{uuid.uuid4()}"
        if len(key) > 200 or not key.strip():
            raise ValueError("Chave de impressão inválida")
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256((role + "\n" + encoded).encode()).hexdigest()
        # Resolve after checking the key so retries work even if configuration changed.
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT digest, status FROM jobs WHERE job_key=?", (key,)).fetchone()
            if old:
                if old["digest"] != digest:
                    raise QueueConflict("Chave já utilizada com outro conteúdo")
                return {"job_key": key, "status": old["status"], "duplicate": True}
            printer = ("log:" + role if os.environ.get("DRIVER_PRINT_MODE", "windows").lower() == "log"
                       else printer_for(role))
            db.execute("""INSERT INTO jobs(job_key, role, printer, payload, digest, status)
                       VALUES (?, ?, ?, ?, ?, 'pending')""", (key, role, printer, encoded, digest))
        self.wake.set()
        return {"job_key": key, "status": "pending", "duplicate": False}

    def _schedule(self):
        while not self.stop_event.is_set():
            try:
                with self.db() as db:
                    rows = db.execute("""SELECT job_key, printer FROM jobs WHERE status='pending'
                                         ORDER BY created_at, rowid""").fetchall()
                for row in rows:
                    printer = row["printer"].casefold()
                    with self.guard:
                        if self.stop_event.is_set() or printer in self.active or len(self.active) >= 8:
                            continue
                        self.active.add(printer)
                    try:
                        with self.db() as db:
                            changed = db.execute("""UPDATE jobs SET status='printing', updated_at=CURRENT_TIMESTAMP
                                WHERE job_key=? AND status='pending'""", (row["job_key"],)).rowcount
                            job = db.execute("SELECT * FROM jobs WHERE job_key=?", (row["job_key"],)).fetchone()
                        if not changed:
                            with self.guard:
                                self.active.discard(printer)
                            continue
                        self.pool.submit(self._print, dict(job), printer)
                    except Exception:
                        with self.guard:
                            self.active.discard(printer)
                        raise
            except Exception:
                logger.exception("Print queue scheduler failed")
            self.wake.wait(0.5)
            self.wake.clear()

    def _print(self, job, printer):
        status, error = "submitted", ""
        try:
            payload = json.loads(job["payload"])
            if os.environ.get("DRIVER_PRINT_MODE", "windows").lower() == "log":
                logger.info("Print job %s (log mode)", job["job_key"])
            else:
                module, function = HANDLERS[job["role"]]
                with printer_override(job["printer"]):
                    getattr(importlib.import_module(module), function)(payload)
            logger.info("Print job %s submitted", job["job_key"])
        except Exception as exc:
            # The spooler may have accepted some data before an exception.
            status, error = "uncertain", type(exc).__name__
            logger.exception("Print job %s needs review", job["job_key"])
        finally:
            try:
                with self.db() as db:
                    db.execute("""UPDATE jobs SET status=?, error=?, updated_at=CURRENT_TIMESTAMP
                                  WHERE job_key=?""", (status, error, job["job_key"]))
            except Exception:
                logger.exception("Could not record outcome for %s", job["job_key"])
            with self.guard:
                self.active.discard(printer)
            self.wake.set()

    def recent(self, limit=100):
        with self.db() as db:
            return [dict(row) for row in db.execute("""SELECT job_key, role, printer, status, error,
                created_at, updated_at FROM jobs ORDER BY rowid DESC LIMIT ?""", (min(limit, 200),))]

    def reprint(self, key, request_id):
        # The caller retains request_id when retrying this manual action.
        new_key = f"{key}:reprint:{request_id}"
        if len(new_key) > 200:
            new_key = "reprint:" + hashlib.sha256(new_key.encode()).hexdigest()
        with self.db() as db:
            row = db.execute("SELECT role, payload FROM jobs WHERE job_key=?", (key,)).fetchone()
        if not row:
            raise KeyError(key)
        return self.enqueue(row["role"], json.loads(row["payload"]), new_key)


print_queue = PrintQueue()
