from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class RegisterSitemap(Sitemap):
    changefreq = "yearly"
    priority = 0.5

    def items(self):
        return ["register_view"]

    def location(self, item):
        return reverse(item)
