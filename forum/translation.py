from modeltranslation.translator import TranslationOptions, register

from .models import Category, ForumPost


@register(Category)
class CategoryTranslationOptions(TranslationOptions):
    fields = ("title",)


@register(ForumPost)
class ForumPostTranslationOptions(TranslationOptions):
    fields = ("title", "content")
