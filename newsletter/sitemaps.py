from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class NewsletterSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.8

    def items(self):
        return ["newsletter_overview"]

    def location(self, item):
        return reverse(item)
