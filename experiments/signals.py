from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import DispatchRecord, ReceiverRecord


@receiver(
    post_save,
    sender=DispatchRecord,
    dispatch_uid="experiments.record_dispatch",
)
def record_dispatch(sender, instance, created, raw, using, **kwargs):
    if created and not raw:
        # Use the sender's database alias, rather than silently writing elsewhere.
        ReceiverRecord.objects.using(using).create(token=instance.token)
