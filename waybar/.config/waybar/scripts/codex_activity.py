"""Track turn boundaries for local Codex sessions with a writer lock."""

from contextlib import closing
from pathlib import Path
import mmap
import os
import re
import sqlite3

# Only match top-level session events. Quoted text and tool results are ignored.
TURN = re.compile(rb'^\{[^\n{}]*"type":"event_msg","payload":\{"type":"(task_started|task_complete|turn_aborted)"', re.M)


class Activity:
    def __init__(self, home=None):
        self.home = home or Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
        self.sessions = {}

    def rollout(self, thread):
        db = self.home / "state_5.sqlite"
        with closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True, timeout=0.05)) as conn:
            row = conn.execute("SELECT rollout_path FROM threads WHERE id=?", (thread,)).fetchone()
        return Path(row[0]) if row else None

    def working(self):
        live = {}
        for lock in (self.home / "thread-writer-locks").glob("*.lock"):
            if lock.name.startswith("."):
                continue
            try:
                session = self.sessions.get(lock.stem)
                if session is None:
                    path = self.rollout(lock.stem)
                    if not path:
                        continue
                    session = Session(path)
                session.update()
                live[lock.stem] = session
            except (OSError, sqlite3.Error):
                continue
        self.sessions = live
        return any(session.busy for session in live.values())


class Session:
    def __init__(self, path):
        self.path = path
        self.offset = 0
        self.busy = False

    def update(self):
        size = self.path.stat().st_size
        if size == self.offset:
            return
        # On startup, look backwards just far enough to find the last boundary.
        # Subsequent checks read only new records, retrying partial lines.
        if size < self.offset:
            self.offset = 0
            self.busy = False
        if not size:
            return
        with self.path.open("rb") as stream, mmap.mmap(stream.fileno(), size, access=mmap.ACCESS_READ) as data:
            end = data.rfind(b"\n", self.offset) + 1
            if not end:
                return
            start = end
            while start > self.offset:
                stop = start
                start = max(self.offset, stop - 65536)
                # Allow the event header to cross a block boundary.
                events = TURN.findall(data, start, min(stop + 256, end))
                if events:
                    self.busy = events[-1] == b"task_started"
                    break
            self.offset = end
