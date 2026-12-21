from allauth.account.signals import user_signed_up
from django.contrib import messages
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .views import actions_after_registration

# Tells the page to hand the iOS app the user id and a device registration token (templates/base.html).
LOGGED_IN_MESSAGE = "logged-in"


@receiver(user_signed_up)
def create_user_profile(sender, request, user, **kwargs):
    actions_after_registration(request, user)


@receiver(user_logged_in)
def announce_login_to_the_app(sender, request, user, **kwargs):
    """Every login (password, registration, Google, Apple) informs the iOS app; requests without messages (tests,
    ``force_login``) are skipped."""
    if request is not None:
        messages.info(request, LOGGED_IN_MESSAGE, fail_silently=True)
