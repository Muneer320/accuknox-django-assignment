import json

from django.core.management.base import BaseCommand

from experiments.demonstrations import (
    synchronous_demo,
    thread_demo,
    transaction_demo,
)
from experiments.rectangle import Rectangle


class Command(BaseCommand):
    help = "Run all three signal proofs and the iterable Rectangle example."

    def handle(self, *args, **options):
        results = {
            "q1_synchronous": synchronous_demo(),
            "q2_same_thread": thread_demo(),
            "q3_explicit_transaction": transaction_demo(atomic=True),
            "q3_default_autocommit": transaction_demo(atomic=False),
            "rectangle": list(Rectangle(length=10, width=5)),
        }
        self.stdout.write(json.dumps(results, indent=2))
        self.stdout.write(self.style.SUCCESS("All demonstrations passed."))
