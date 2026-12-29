from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from core.content_pages import ContentPage


# Create your models here.
class Category(models.Model):
    title = models.CharField(max_length=100)

    def __str__(self):
        return self.title


class ForumPost(ContentPage, models.Model):
    detail_url_name = "post_detail"

    title = models.CharField(max_length=100)
    content = models.TextField()
    date_time = models.DateTimeField(default=timezone.now)
    creator = models.ForeignKey(User, on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="forum_category")

    def __str__(self):
        return self.title


class Answer(models.Model):
    content = models.TextField()
    date_time = models.DateTimeField(default=timezone.now)
    creator = models.ForeignKey(User, on_delete=models.CASCADE)
    forum_post = models.ForeignKey(ForumPost, on_delete=models.CASCADE, related_name="answers")

    def __str__(self):
        return f"Antwort von {self.creator} auf {self.forum_post.title}"
