from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Petition


class PetitionsOverviewSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return ["petitions_overview"]

    def location(self, item):
        return reverse(item)


class PetitionDetailSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Petition.objects.order_by("id")

    def lastmod(self, obj):
        return obj.created_at

    def location(self, obj):
        return reverse("petition_detail", args=[obj.id])
