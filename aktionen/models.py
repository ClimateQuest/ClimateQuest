from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class AktionenListe(models.Model):
    # name, mengeBeschreibung, mengeBeschreibungSingular, anmerkung and source are translated (see translation.py)
    name = models.CharField(max_length=100, unique=True)

    klimapunkte = models.FloatField()

    mengeBeschreibung = models.CharField(max_length=100)

    mengeBeschreibungSingular = models.CharField(max_length=100)

    anmerkung = models.CharField(max_length=500)

    source = models.CharField(max_length=1000)

    max = models.FloatField(default=0.0)

    # Days one unit of this action blocks (e.g. 7 for a vegetarian "week"); empty for units that are no time span.
    period_days = models.PositiveSmallIntegerField(null=True, blank=True)

    track_weekly = models.BooleanField(default=False)

    track_kilometerly = models.BooleanField(default=False)

    forbidden_in_same_period = models.ManyToManyField("self", blank=True)
    category = models.ForeignKey("Category", on_delete=models.CASCADE, related_name="actions", null=True, blank=True)

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)  # translated

    def __str__(self):
        return self.name


class Aktion(models.Model):
    description = models.CharField(max_length=200, blank=True, null=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    quantity = models.FloatField()
    aktion = models.ForeignKey(AktionenListe, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.now)
    # Factor of a bonus event that was running when the action was added (see ``BonusEvent``); fixed afterwards.
    multiplier = models.FloatField(default=1.0)

    def save(self, *args, **kwargs):
        if self._state.adding and self.multiplier == 1.0:
            self.multiplier = BonusEvent.current_multiplier()
        super().save(*args, **kwargs)

    @property
    def impact(self):
        return self.quantity * self.aktion.klimapunkte * self.multiplier

    def __str__(self):
        return f"{self.aktion.name} ({self.user})"


class TrackedActions(models.Model):
    action = models.ForeignKey(AktionenListe, on_delete=models.CASCADE, related_name="tracked_actions")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tracked_actions")
    since = models.DateField(default=timezone.now)

    def __str__(self):
        return f"{self.action.name} --> ({self.user})"


class BonusEvent(models.Model):
    """Time-limited bonus: every action added while the event runs earns ``multiplier`` times its climate points."""

    name = models.CharField(max_length=100)
    start = models.DateTimeField(default=timezone.now)
    end = models.DateTimeField()
    multiplier = models.FloatField(default=2.0, validators=[MinValueValidator(1.0)])
    # Announcement shown with the countdown on the dashboard, e.g. "Due to Christmas, ..." (translated).
    text = models.TextField(blank=True)

    class Meta:
        ordering = ["-end"]

    def __str__(self):
        return f"{self.name} (x{self.multiplier:g})"

    def clean(self):
        if self.start and self.end and self.end <= self.start:
            raise ValidationError({"end": "The end must be after the start."})

    @classmethod
    def active(cls, now=None):
        now = now or timezone.now()
        return cls.objects.filter(start__lte=now, end__gt=now)

    @classmethod
    def current(cls, now=None):
        """The running event with the highest multiplier (overlapping events do not add up), or None."""
        return cls.active(now).order_by("-multiplier", "end").first()

    @classmethod
    def current_multiplier(cls, now=None):
        event = cls.current(now)
        return event.multiplier if event else 1.0
