"""Executable evidence for synchronous receivers and database transactions."""

import threading
import time
import uuid
from contextlib import nullcontext

from django.db import connection, transaction
from django.dispatch import Signal

from .models import DispatchRecord, ReceiverRecord


def synchronous_demo():
    signal = Signal()
    events = []

    def receiver(sender, **kwargs):
        events.append("receiver started")
        time.sleep(0.05)
        events.append("receiver finished")

    signal.connect(receiver, weak=False)
    events.append("before send")
    started = time.perf_counter()
    signal.send(sender=synchronous_demo)
    elapsed = time.perf_counter() - started
    events.append("after send")
    expected = [
        "before send",
        "receiver started",
        "receiver finished",
        "after send",
    ]
    if events != expected:
        raise AssertionError(f"Unexpected execution order: {events}")
    # Ordering is the proof; elapsed time is supporting information, not a test
    # threshold that could fail on a busy machine.
    return {"events": events, "elapsed_seconds": elapsed}


def thread_demo():
    signal = Signal()
    caller = threading.current_thread()
    observed = {}

    def receiver(sender, **kwargs):
        current = threading.current_thread()
        observed.update(
            caller_id=caller.ident,
            receiver_id=current.ident,
            same_thread=current is caller,
        )

    signal.connect(receiver, weak=False)
    signal.send(sender=thread_demo)
    if not observed.get("same_thread"):
        raise AssertionError("The receiver did not run in the caller's thread")
    return observed


class DemonstrationRollback(Exception):
    """An intentional caller failure, after post_save has run."""


def transaction_demo(*, atomic):
    if not connection.get_autocommit() or connection.in_atomic_block:
        raise RuntimeError("Run this demonstration outside an existing transaction")

    token = uuid.uuid4()
    inside = {}
    try:
        with transaction.atomic() if atomic else nullcontext():
            DispatchRecord.objects.create(token=token)
            inside = {
                "in_atomic_block": connection.in_atomic_block,
                "caller_rows": DispatchRecord.objects.filter(token=token).count(),
                "receiver_rows": ReceiverRecord.objects.filter(token=token).count(),
            }
            if inside["caller_rows"] != 1 or inside["receiver_rows"] != 1:
                raise AssertionError("The receiver must finish before caller failure")
            raise DemonstrationRollback("Fail in the caller after post_save")
    except DemonstrationRollback:
        pass

    after = {
        "caller_rows": DispatchRecord.objects.filter(token=token).count(),
        "receiver_rows": ReceiverRecord.objects.filter(token=token).count(),
    }
    expected = 0 if atomic else 1
    try:
        if after != {"caller_rows": expected, "receiver_rows": expected}:
            raise AssertionError(f"Unexpected database outcome: {after}")
        return {"atomic": atomic, "inside": inside, "after_exception": after}
    finally:
        # Remove only this run's committed control rows; atomic rows rolled back.
        DispatchRecord.objects.filter(token=token).delete()
        ReceiverRecord.objects.filter(token=token).delete()
