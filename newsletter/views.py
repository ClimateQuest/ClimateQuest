from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import QuerySet
from django.shortcuts import render, redirect
from django.urls import reverse

from core.all_messages import all_messages
from utils.functions import create_notification, clean_html
from .models import Newsletter

# Create your views here.
def newsletter_overview(request):
    newsletters: QuerySet[Newsletter] = Newsletter.objects.all().order_by(Newsletter.created_at)
    return render(request, "./newsletter_overview.html", {"newsletters": newsletters})

def newsletter_detail(request, newsletter_id):
    newsletter: Newsletter = Newsletter.objects.get(id=newsletter_id)
    return render(request, "./newsletter_detail.html", {"newsletter": newsletter})

# ToDo: Add both overview and detail, add overview to dashboard and home; add newsletter setting

def add_newsletter(request):
    if request.method == "POST":
        title_de = request.POST.get("title_de")
        content_de = request.POST.get("content_de")
        title_en = request.POST.get("title_en")
        content_en = request.POST.get("content_en")
        if title_de != "" and content_de != "" and title_de is not None and content_de is not None and title_en != "" and content_en != "" and title_en is not None and content_en is not None:
            newsletter = Newsletter.objects.create(title_de=title_de, content_de=clean_html(content_de), title_en=title_en, content_en=clean_html(content_en))
            send_newsletter(request, newsletter.id, content_de, content_en)
            messages.success(request, all_messages["newsletter_created"])
            return redirect("newsletter_detail", newsletter.id)
        else:
            messages.error(request, all_messages["missing_required_inputs"])
    return render(request, "./add_newsletter.html")

def send_newsletter(request, newsletter_id, content_de, content_en):
    # users = User.objects.filter(usererweitert__newsletter=True)
    users = User.objects.filter(username="Paul")
    for user in users:
        create_notification(request, notification_de=content_de, notification_en=content_en, user=user, url=reverse("newsletter_detail", args=[newsletter_id]), newsletter=True)