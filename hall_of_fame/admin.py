from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from hall_of_fame.models import HallOfFameData, HallOfFameEntry

admin.site.register(HallOfFameEntry, TranslationAdmin)
admin.site.register(HallOfFameData, TranslationAdmin)
