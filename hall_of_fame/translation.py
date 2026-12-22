from modeltranslation.translator import TranslationOptions, register

from .models import HallOfFameData, HallOfFameEntry


@register(HallOfFameEntry)
class HallOfFameEntryTranslationOptions(TranslationOptions):
    fields = ("description",)


@register(HallOfFameData)
class HallOfFameDataTranslationOptions(TranslationOptions):
    fields = ("to_do",)
