from django import template
from django.conf import settings
from django.template.defaultfilters import floatformat

register = template.Library()


@register.filter
def kp(value):
    """Format a number with the global KLIMAPUNKTE_DECIMALS setting (e.g. -4 or -2)."""
    return floatformat(value, settings.KLIMAPUNKTE_DECIMALS)
