from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Artikel


class ArtikelDetailSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.9

    def items(self):
        # Blocked articles are hidden content and must not be offered to search engines.
        return Artikel.objects.filter(blocked=False)

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return reverse("artikel_detail", args=[obj.id])


class ArtikelOverviewSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.8

    def items(self):
        return ["artikel_overview"]

    def location(self, item):
        return reverse(item)
