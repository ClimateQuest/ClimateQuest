from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class NewsletterSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.8

    def items(self):
        return ["newletter_overview"]

    def location(self, item):
        return reverse(item)
