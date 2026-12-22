from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import Answer, Event, Question


class EventAdmin(TranslationAdmin):
    list_display = ("name", "date_time", "creator")
    filter_horizontal = ("participants", "questions")


class QuestionAdmin(admin.ModelAdmin):
    list_display = ("question",)
    filter_horizontal = ("answers",)


admin.site.register(Event, EventAdmin)
admin.site.register(Question, QuestionAdmin)
admin.site.register(Answer)
