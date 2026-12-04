# AccuKnox Django trainee assignment

I demonstrate Django signal execution order, thread identity and transaction
behavior in a runnable Django project. The project also includes the requested
iterable `Rectangle` class.

## Run

Python 3.11 or newer. The dependency file pins the versions used for verification,
including Django 5.2.20. SQLite is included with Python; no external service is
needed.

```sh
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```sh
# macOS / Linux
source .venv/bin/activate
```

Then run:

```sh
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py demonstrate
python manage.py test --verbosity 2
```

The demonstration command checks its observations and prints JSON followed by
`All demonstrations passed.` It removes only its own committed control rows.
The test runner uses a separate temporary database.

## 1. Are signals synchronous or asynchronous by default?

**Synchronous for the ordinary `Signal.send()` path with synchronous receivers.**
The caller waits for the receiver to complete before continuing.

In [`synchronous_demo()`](experiments/demonstrations.py), I register a receiver
that records its start, waits briefly, then records its completion. The caller
records an event immediately before and after `send()`:

```text
before send
receiver started
receiver finished
after send
```

The command checks this exact order. Elapsed time is printed as supporting
information; there is no fragile timing threshold in the test.

Modern Django also supports `asend()` and asynchronous receivers. Those are
explicitly different call paths; these demonstrations use normal synchronous
functions. The assignment links Django 3.2 documentation, but does not require
installing that unsupported release.

## 2. Do signals use the same thread as their caller?

**Yes, for a synchronous receiver invoked through `send()`.**
In [`thread_demo()`](experiments/demonstrations.py), I capture
`threading.current_thread()` before sending the signal and compare it with the
thread object inside the receiver. The output contains both thread IDs and
`"same_thread": true`.

I also run this proof from a worker thread in the tests. The receiver follows
that worker; it does not automatically move to the main thread. Async adaptation
or a receiver explicitly starting a worker is outside this conclusion.

## 3. Do signals share the caller's database transaction?

**A synchronous receiver shares an active transaction on the same database
connection. Sending a signal does not create a transaction.** Django defaults to
autocommit, so caller and receiver writes are not automatically one atomic unit.

I use an actual model `post_save` signal:

- The caller inserts a `DispatchRecord`.
- The receiver inserts a `ReceiverRecord` using the supplied database alias.
- The caller raises an intentional exception after the receiver has finished.

The two models have no foreign key, so cascading deletion cannot explain the
receiver row disappearing.

| Experiment | Before caller exception | After caller exception |
| --- | --- | --- |
| Inside `transaction.atomic()` | Both rows exist | Both rows rolled back |
| Default autocommit | Both rows exist | Both rows remain committed |

The runnable code is in [`transaction_demo()`](experiments/demonstrations.py),
with the receiver in [`signals.py`](experiments/signals.py). I deliberately use
`TransactionTestCase` for these checks: ordinary Django `TestCase` wraps tests in
a transaction and would obscure the autocommit control.

This does not imply that external effects, another database connection, queued
work or `transaction.on_commit()` callbacks roll back with the caller.

## Iterable Rectangle

[`Rectangle`](experiments/rectangle.py) requires two integer dimensions and
yields the length dictionary first, then the width dictionary:

```python
rectangle = Rectangle(length=10, width=5)
print(list(rectangle))
# [{'length': 10}, {'width': 5}]
```

Each call to `iter(rectangle)` creates an independent generator. Repeated and
interleaved iteration work without retaining an exhausted iterator on the
instance. I treat `width` as a string key, matching the supplied `length` example.
Non-integers, including booleans, are rejected. The brief does not require a
positive-only restriction, so none is added.

## Verification

The 17 checks cover execution order, caller and worker thread identity, rollback,
autocommit, receiver exceptions, duplicate saves, demonstration cleanup, the root
route, and Rectangle construction, types, order, exhaustion and repeatability.

Optional local HTTP check:

```sh
python manage.py runserver 127.0.0.1:8000
```

The root route only lists the runnable commands; the assignment's proofs are
executed through `manage.py demonstrate` and the test suite.

## References

- [Assignment-linked Django 3.2 signal documentation](https://docs.djangoproject.com/en/3.2/topics/signals/)
- [Django 5.2 signal dispatch and async adaptation](https://docs.djangoproject.com/en/5.2/topics/signals/#sending-signals)
- [Django transaction management and default autocommit](https://docs.djangoproject.com/en/5.2/topics/db/transactions/)

Muneer Alam
