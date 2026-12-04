from django.db import models


class DispatchRecord(models.Model):
    token = models.UUIDField(unique=True)


class ReceiverRecord(models.Model):
    # No foreign key: a missing receiver row cannot be explained by a cascade.
    token = models.UUIDField()
