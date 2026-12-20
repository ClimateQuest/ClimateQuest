from django.urls import path
from .views import newsletter_overview, newsletter_detail, add_newsletter

urlpatterns = [
    path('newsletter_overview/', newsletter_overview, name="newsletter_overview"),
    path('newsletter_detail/<int:newsletter_id>', newsletter_detail, name="newsletter_detail"),
    path('add_newsletter/', add_newsletter, name="add_newsletter"),
]