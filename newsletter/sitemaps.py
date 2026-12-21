from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Newsletter


class NewsletterSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.8

    def items(self):
        return ["newsletter_overview"]

    def location(self, item):
        return reverse(item)


class NewsletterDetailSitemap(Sitemap):
    changefreq = "yearly"
    priority = 0.6

    def items(self):
        return Newsletter.objects.order_by("id")

    def lastmod(self, obj):
        return obj.created_at

    def location(self, obj):
        return reverse("newsletter_detail", args=[obj.id])
