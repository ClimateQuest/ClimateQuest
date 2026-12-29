import html
import re

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator, slugify

# slugify() only drops the dots of umlauts and loses "ß" completely.
TRANSLITERATIONS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})
# Tags that separate words although the HTML has no space between them.
BLOCK_BREAKS = re.compile(r"<(?:br|/p|/h[1-6]|/li|/div|/td|/th|/blockquote)\b[^>]*>", re.IGNORECASE)
MAX_SLUG_LENGTH = 80
EXCERPT_LENGTH = 155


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


class Artikel(models.Model):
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

    @property
    def slug(self) -> str:
        """Words of the title in the active language, for a readable address. Empty without Latin letters."""
        return slugify((self.name or "").translate(TRANSLITERATIONS))[:MAX_SLUG_LENGTH].strip("-_")

    def get_absolute_url(self) -> str:
        if not self.slug:
            return reverse("artikel_detail", args=[self.pk])
        return reverse("artikel_detail_slug", args=[self.pk, self.slug])

    def excerpt(self) -> str:
        """Beginning of the text as plain text, for search results and social media previews."""
        text = html.unescape(strip_tags(BLOCK_BREAKS.sub(" ", self.content or "")))
        return Truncator(" ".join(text.split())).chars(EXCERPT_LENGTH)

    def __str__(self):
        return self.name
