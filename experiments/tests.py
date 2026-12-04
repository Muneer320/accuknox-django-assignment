import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from unittest import TestCase as SimpleTestCase

from django.core.management import call_command
from django.db import transaction
from django.db.models.signals import post_save
from django.test import SimpleTestCase as DjangoSimpleTestCase
from django.test import TransactionTestCase

from .demonstrations import synchronous_demo, thread_demo, transaction_demo
from .models import DispatchRecord, ReceiverRecord
from .rectangle import Rectangle


class SignalExecutionTests(SimpleTestCase):
    def test_receiver_finishes_before_send_returns(self):
        result = synchronous_demo()
        self.assertEqual(
            result["events"],
            ["before send", "receiver started", "receiver finished", "after send"],
        )

    def test_receiver_uses_caller_thread(self):
        result = thread_demo()
        self.assertTrue(result["same_thread"])
        self.assertEqual(result["caller_id"], threading.get_ident())
        self.assertEqual(result["receiver_id"], result["caller_id"])

    def test_caller_may_be_a_worker_thread(self):
        with ThreadPoolExecutor(max_workers=1) as executor:
            result = executor.submit(thread_demo).result(timeout=5)
        self.assertTrue(result["same_thread"])
        self.assertNotEqual(result["caller_id"], threading.get_ident())


class TransactionTests(TransactionTestCase):
    # TestCase's implicit outer transaction would hide default autocommit.
    def test_caller_and_receiver_both_roll_back_inside_atomic(self):
        result = transaction_demo(atomic=True)
        self.assertEqual(
            result["inside"],
            {"in_atomic_block": True, "caller_rows": 1, "receiver_rows": 1},
        )
        self.assertEqual(result["after_exception"], {"caller_rows": 0, "receiver_rows": 0})

    def test_autocommit_does_not_create_a_shared_atomic_unit(self):
        result = transaction_demo(atomic=False)
        self.assertFalse(result["inside"]["in_atomic_block"])
        self.assertEqual(result["after_exception"], {"caller_rows": 1, "receiver_rows": 1})
        self.assertEqual(DispatchRecord.objects.count(), 0)
        self.assertEqual(ReceiverRecord.objects.count(), 0)

    def test_receiver_error_rolls_back_caller_in_atomic(self):
        token = uuid.uuid4()

        def fail(sender, **kwargs):
            raise ValueError("intentional receiver failure")

        post_save.connect(fail, sender=DispatchRecord, weak=False)
        try:
            with self.assertRaisesMessage(ValueError, "intentional receiver failure"):
                with transaction.atomic():
                    DispatchRecord.objects.create(token=token)
        finally:
            post_save.disconnect(fail, sender=DispatchRecord)
        self.assertFalse(DispatchRecord.objects.filter(token=token).exists())
        self.assertFalse(ReceiverRecord.objects.filter(token=token).exists())

    def test_receiver_error_does_not_undo_autocommitted_save(self):
        token = uuid.uuid4()

        def fail(sender, **kwargs):
            raise ValueError("intentional receiver failure")

        post_save.connect(fail, sender=DispatchRecord, weak=False)
        try:
            with self.assertRaisesMessage(ValueError, "intentional receiver failure"):
                DispatchRecord.objects.create(token=token)
        finally:
            post_save.disconnect(fail, sender=DispatchRecord)
        self.assertTrue(DispatchRecord.objects.filter(token=token).exists())
        self.assertTrue(ReceiverRecord.objects.filter(token=token).exists())

    def test_demo_rejects_an_existing_outer_transaction(self):
        with transaction.atomic():
            with self.assertRaisesMessage(RuntimeError, "outside an existing transaction"):
                transaction_demo(atomic=True)

    def test_updating_a_record_does_not_create_an_extra_receipt(self):
        record = DispatchRecord.objects.create(token=uuid.uuid4())
        record.save()
        self.assertEqual(ReceiverRecord.objects.filter(token=record.token).count(), 1)

    def test_command_runs_every_proof_and_cleans_up(self):
        output = StringIO()
        call_command("demonstrate", stdout=output, no_color=True)
        self.assertIn('"q3_default_autocommit"', output.getvalue())
        self.assertIn("All demonstrations passed.", output.getvalue())
        self.assertEqual(DispatchRecord.objects.count(), 0)
        self.assertEqual(ReceiverRecord.objects.count(), 0)


class RectangleTests(SimpleTestCase):
    def test_dimensions_are_yielded_in_the_requested_order(self):
        self.assertEqual(list(Rectangle(10, 5)), [{"length": 10}, {"width": 5}])

    def test_iteration_ends_after_two_items(self):
        iterator = iter(Rectangle(3, 4))
        self.assertEqual(next(iterator), {"length": 3})
        self.assertEqual(next(iterator), {"width": 4})
        with self.assertRaises(StopIteration):
            next(iterator)

    def test_repeated_and_interleaved_iterations_are_independent(self):
        rectangle = Rectangle(3, 4)
        first, second = iter(rectangle), iter(rectangle)
        self.assertEqual(next(first), {"length": 3})
        self.assertEqual(list(second), [{"length": 3}, {"width": 4}])
        self.assertEqual(list(first), [{"width": 4}])
        self.assertEqual(list(rectangle), [{"length": 3}, {"width": 4}])

    def test_both_dimensions_are_required(self):
        with self.assertRaises(TypeError):
            Rectangle(3)

    def test_non_integer_dimensions_are_rejected(self):
        for length, width in [(3.0, 4), (3, "4"), (True, 4), (3, None)]:
            with self.subTest(length=length, width=width):
                with self.assertRaises(TypeError):
                    Rectangle(length, width)

    def test_integer_values_have_no_unrequested_positivity_constraint(self):
        self.assertEqual(list(Rectangle(0, -2)), [{"length": 0}, {"width": -2}])


class ProjectTests(DjangoSimpleTestCase):
    def test_project_has_a_working_root_route(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["run_demonstrations"], "python manage.py demonstrate")
