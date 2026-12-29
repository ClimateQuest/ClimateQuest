from django.db import models

from core.content_pages import ContentPage


# Create your models here.
class Newsletter(ContentPage, models.Model):
    detail_url_name = "newsletter_detail"

    title = models.CharField(max_length=200)
    content = models.TextField()
    created_at = models.DateField(auto_now_add=True)
