from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class MobileAppsSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.4

    def items(self):
        return ["mobile_apps"]

    def location(self, item):
        return reverse(item)


class AknachhaltigkeitSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.1

    def items(self):
        return ["aknachhaltigkeit"]

    def location(self, item):
        return reverse(item)


class FactsSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.8

    def items(self):
        return ["facts"]

    def location(self, item):
        return reverse(item)
