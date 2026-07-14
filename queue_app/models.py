from django.db import models
from django.utils import timezone


BRANCH_CHOICES = [
    ('', 'Not Set'),
    ('Gurgaon', 'Gurgaon'),
    ('Dwarka', 'Dwarka'),
    ('Preet Vihar', 'Preet Vihar'),
    ('Green Park', 'Green Park'),
]


class DayState(models.Model):
    date = models.DateField(default=timezone.localdate, unique=True)
    junior_current = models.PositiveIntegerField(default=0)
    senior_current = models.PositiveIntegerField(default=0)
    total_issued = models.PositiveIntegerField(default=0)
    branch = models.CharField(max_length=50, choices=BRANCH_CHOICES, blank=True, default='')
    names_enabled = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Day State"

    def __str__(self):
        return f"{self.date} | {self.branch or 'No branch'} | J:{self.junior_current} S:{self.senior_current} Issued:{self.total_issued}"

    @classmethod
    def today(cls):
        obj, _ = cls.objects.get_or_create(date=timezone.localdate())
        return obj


class Token(models.Model):
    number = models.PositiveIntegerField()
    name = models.CharField(max_length=100)
    date = models.DateField(default=timezone.localdate)

    class Meta:
        unique_together = ('number', 'date')

    def __str__(self):
        return f"#{self.number} — {self.name} ({self.date})"


class ResetLog(models.Model):
    reset_at = models.DateTimeField(auto_now_add=True)
    reset_by = models.CharField(max_length=100)

    def __str__(self):
        return f"Reset by {self.reset_by} at {self.reset_at}"
