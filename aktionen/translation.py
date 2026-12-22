from modeltranslation.translator import TranslationOptions, register

from .models import AktionenListe, BonusEvent, Category


@register(AktionenListe)
class AktionenListeTranslationOptions(TranslationOptions):
    fields = ("name", "mengeBeschreibung", "mengeBeschreibungSingular", "anmerkung", "source")


@register(Category)
class CategoryTranslationOptions(TranslationOptions):
    fields = ("name",)


@register(BonusEvent)
class BonusEventTranslationOptions(TranslationOptions):
    fields = ("text",)
