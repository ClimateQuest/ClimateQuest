from django.urls import path

from .views import add_newsletter, newsletter_detail, newsletter_overview

urlpatterns = [
    path("newsletter_overview/", newsletter_overview, name="newsletter_overview"),
    path("newsletter_detail/<int:newsletter_id>", newsletter_detail, name="newsletter_detail"),
    path("newsletter_detail/<int:newsletter_id>-<slug:slug>", newsletter_detail, name="newsletter_detail_slug"),
    path("add_newsletter/", add_newsletter, name="add_newsletter"),
]
