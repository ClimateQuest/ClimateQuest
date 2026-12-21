from modeltranslation.translator import TranslationOptions, register

from .models import Category, Petition, Update


@register(Category)
class CategoryTranslationOptions(TranslationOptions):
    fields = ("title",)


@register(Petition)
class PetitionTranslationOptions(TranslationOptions):
    fields = ("title", "content")


@register(Update)
class PetitionUpdateTranslationOptions(TranslationOptions):
    fields = ("title", "content")
