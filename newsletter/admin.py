from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from newsletter.models import Newsletter

admin.site.register(Newsletter, TranslationAdmin)
