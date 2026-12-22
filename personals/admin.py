from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import IOSDevice, Level, TreeCodes, UserErweitert


class UserErweitertAdmin(admin.ModelAdmin):
    filter_horizontal = ("planted_trees",)


admin.site.register(UserErweitert, UserErweitertAdmin)
admin.site.register(TreeCodes)
admin.site.register(IOSDevice)


@admin.register(Level)
class LevelAdmin(TranslationAdmin):
    list_display = ("klimapunkte", "description")
    ordering = ("klimapunkte",)
