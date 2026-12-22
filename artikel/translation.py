from modeltranslation.translator import TranslationOptions, register

from .models import Artikel, Category


@register(Category)
class CategoryTranslationOptions(TranslationOptions):
    fields = ("title",)


@register(Artikel)
class ArtikelTranslationOptions(TranslationOptions):
    fields = ("name", "content")
