from django.conf import settings
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models, transaction


class TreeCodes(models.Model):
    code = models.CharField(max_length=100)
    redeemURL = models.URLField()
    sponsor = models.CharField(max_length=100)
    planted = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.sponsor} --> {self.code}"


# Long enough for every language code Django knows (e.g. "zh-hans") and every IANA time zone name.
LANGUAGE_CODE_MAX_LENGTH = 15
TIME_ZONE_MAX_LENGTH = 64


def default_language_code():
    return settings.LANGUAGE_CODE


class UserErweitert(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, unique=True)
    mailinglist = models.BooleanField(default=True)
    newsletter = models.BooleanField(default=True)
    mail_verified = models.BooleanField(default=False)
    statement = models.TextField(default="Hallo. Ich benutze ClimateQuest.")
    weekly_goal = models.PositiveIntegerField(default=20, validators=[MinValueValidator(1)])
    planted_trees = models.ManyToManyField(TreeCodes, blank=True)
    allows_data_view = models.BooleanField(default=False)
    lang = models.CharField(max_length=LANGUAGE_CODE_MAX_LENGTH, default=default_language_code)
    # IANA time zone name (e.g. "Europe/Berlin"); empty = not chosen yet, the site's TIME_ZONE is used.
    time_zone = models.CharField(max_length=TIME_ZONE_MAX_LENGTH, blank=True, default="")
    additional_klimapunkte = models.FloatField(default=0)
    show_tour_banner = models.BooleanField(default=True)
    # The user whose invitation link this user registered with (who received the referral bonus).
    referred_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="referrals")

    @property
    def given_credits(self):
        return self.planted_trees.count()

    def plant_tree(self):
        """Assign one unused tree code to this user. Returns False if there are none left."""
        with transaction.atomic():
            # skip_locked: concurrent requests must not hand out the same code twice.
            tree_code = TreeCodes.objects.select_for_update(skip_locked=True).filter(planted=False).first()
            if not tree_code:
                return False
            tree_code.planted = True
            tree_code.save(update_fields=["planted"])
            self.planted_trees.add(tree_code)
        return True

    def __str__(self):
        return self.user.username


# Wichtig: Immer auch ein Level ab 0 Punkten haben, sonst kommt es zu Fehlern
class Level(models.Model):
    klimapunkte = models.IntegerField()
    description = models.CharField(max_length=100)  # translated (see translation.py)

    def __str__(self):
        return f"{self.description}"


class IOSDevice(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="ios_devices")
    apns_token = models.CharField(max_length=200, unique=True)
    bundle_id = models.CharField(max_length=200, blank=True)
    app_version = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} - {self.apns_token[:12]}..."
