from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import Aktion, AktionenListe, BonusEvent, Category, TrackedActions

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


@admin.register(BonusEvent)
class BonusEventAdmin(admin.ModelAdmin):
    list_display = ("name", "multiplier", "start", "end")
    list_filter = ("multiplier",)
    search_fields = ("name",)
