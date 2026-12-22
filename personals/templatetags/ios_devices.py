from django import template

from personals.ios_devices import registration_token

register = template.Library()


@register.simple_tag
def ios_registration_token(user) -> str:
    """Signed token the iOS app sends back when it registers its push token (see personals.ios_devices)."""
    return registration_token(user)
