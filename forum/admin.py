from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import Answer, Category, ForumPost

admin.site.register(ForumPost, TranslationAdmin)
admin.site.register(Answer)
admin.site.register(Category, TranslationAdmin)
