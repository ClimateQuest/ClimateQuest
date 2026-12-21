from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import Aktion, AktionenListe, Category, TrackedActions

admin.site.register(Aktion)
admin.site.register(TrackedActions)


@admin.register(AktionenListe)
class AktionenListeAdmin(TranslationAdmin):
    list_display = ("name", "klimapunkte", "mengeBeschreibung", "category")
    search_fields = ("name", "mengeBeschreibung", "anmerkung")
    list_filter = ("klimapunkte",)
    ordering = ("name",)
    filter_horizontal = ("forbidden_in_same_period",)


@admin.register(Category)
class CategoryAdmin(TranslationAdmin):
    list_display = ("name",)
    search_fields = ("name",)
