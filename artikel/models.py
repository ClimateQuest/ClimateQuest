from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from core.content_pages import ContentPage


# Create your models here.
class Answer(models.Model):
    answer = models.TextField()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="artikel_answer")
    date_time = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.answer


class Comment(models.Model):
    comment = models.TextField()
    answers = models.ManyToManyField(Answer, related_name="comment", blank=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="artikel_comment")
    date_time = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.comment


class Category(models.Model):
    title = models.CharField(max_length=100)

    def __str__(self):
        return self.title


class Artikel(ContentPage, models.Model):
    detail_url_name = "artikel_detail"
    title_field = "name"

    name = models.CharField(max_length=100)  # translated (see translation.py)
    content = models.TextField()  # translated
    comments = models.ManyToManyField(Comment, related_name="artikel", blank=True)
    creator = models.ForeignKey(User, on_delete=models.CASCADE)
    like = models.ManyToManyField(User, blank=True, related_name="artikel_like")
    updated_at = models.DateField(auto_now=True)
    created_at = models.DateField(auto_now_add=True)
    verified = models.BooleanField(default=False)
    blocked = models.BooleanField(default=False)
    msg_if_wrong = models.CharField(max_length=100, blank=True, null=True, default=None)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="artikel_category")

    def clean(self):
        if self.verified and self.msg_if_wrong:
            raise ValidationError(
                {
                    "verified": "verified darf nur True sein, wenn msg_if_wrong leer ist.",
                    "msg_if_wrong": "msg_if_wrong muss leer sein, wenn verified True ist.",
                }
            )

    def like_count(self):
        return self.like.count()

    def __str__(self):
        return self.name
