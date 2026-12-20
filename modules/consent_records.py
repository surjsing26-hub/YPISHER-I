"""Read and update the local JSON consent record without storing visitor identifiers."""

import json
import os
from pathlib import Path

from config import CONSENT_RECORDS_FILE


def _lock_file(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
    if os.fstat(handle.fileno()).st_size == 0:
        handle.write(b"[]")
        handle.flush()
    handle.seek(0)


def _unlock_file(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _read_locked(handle):
    handle.seek(0)
    contents = handle.read().decode("utf-8").strip()
    if not contents:
        return []
    records = json.loads(contents)
    if not isinstance(records, list):
        raise ValueError("Consent records file must contain a JSON array.")
    return records


def read_records(path=None):
    record_path = Path(path or CONSENT_RECORDS_FILE)
    if not record_path.exists():
        return []
    with record_path.open("r+b") as handle:
        _lock_file(handle)
        try:
            return _read_locked(handle)
        finally:
            _unlock_file(handle)


def remove_session_records(session_id, path=None):
    record_path = Path(path or CONSENT_RECORDS_FILE)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    with record_path.open("a+b") as handle:
        _lock_file(handle)
        try:
            records = _read_locked(handle)
            retained = [
                record for record in records
                if not isinstance(record, dict) or record.get("session_id") != session_id
            ]
            handle.seek(0)
            handle.truncate()
            handle.write(json.dumps(retained, indent=2).encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        finally:
            _unlock_file(handle)
    if os.name != "nt":
        record_path.chmod(0o600)
