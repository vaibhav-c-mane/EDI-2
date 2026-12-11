"""Live waiting time.

The waiting time entered at registration is where the clock starts. While the
backend runs, a background thread adds the real minutes that pass to every
patient whose status is "Waiting" and recomputes their priority (the score gets
+1 per 20 minutes of waiting, see priority.py). Admitted and discharged patients
stop counting.

The clock counts while the backend process is running: if the server is stopped,
waiting times pause and continue from the same value after a restart. Run one
backend process (the usual `uvicorn app.main:app`); several workers would each
add the minutes.
"""
import threading
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Patient
from app.services.priority import apply_priority

MAX_WAIT_MINUTES = 10080  # 7 days, the same limit the patient form accepts
CHECK_EVERY_SECONDS = 15

_started = False
_lock = threading.Lock()


def add_waiting_minutes(db: Session, minutes: int) -> int:
    """Add `minutes` to every waiting patient, re-score them, and commit.
    Rows are locked so an edit saved at the same moment is never overwritten."""
    if minutes <= 0:
        return 0
    patients = db.scalars(
        select(Patient).where(Patient.status == "Waiting").order_by(Patient.id).with_for_update()
    ).all()
    changed = 0
    for p in patients:
        new_wait = min(MAX_WAIT_MINUTES, p.waiting_time_minutes + minutes)
        if new_wait != p.waiting_time_minutes:
            p.waiting_time_minutes = new_wait
            apply_priority(p)
            changed += 1
    db.commit()
    return changed


def _run() -> None:
    from app.database import SessionLocal

    counted_until = time.monotonic()
    while True:
        time.sleep(CHECK_EVERY_SECONDS)
        minutes = int((time.monotonic() - counted_until) // 60)
        if minutes < 1:
            continue
        db = SessionLocal()
        try:
            add_waiting_minutes(db, minutes)
            counted_until += minutes * 60
        except Exception as exc:  # database down: try again on the next check
            db.rollback()
            print(f"[wait clock] could not update waiting times: {exc}")
        finally:
            db.close()


def start_wait_clock() -> None:
    """Start the background clock once per process."""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_run, name="wait-clock", daemon=True).start()
