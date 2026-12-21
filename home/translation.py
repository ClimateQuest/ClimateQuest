from modeltranslation.translator import TranslationOptions, register

from .models import Benachrichtigung


@register(Benachrichtigung)
class BenachrichtigungTranslationOptions(TranslationOptions):
    fields = ("benachrichtigung",)
