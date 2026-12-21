from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from django.urls import reverse

from core.all_messages import all_messages
from utils.functions import clean_html, create_notification

from .models import Newsletter

NEWSLETTER_FIELDS = ("title_de", "title_en", "content_de", "content_en")


def newsletter_overview(request):
    newsletters = Newsletter.objects.order_by("-created_at", "-id")
    return render(request, "newsletter_overview.html", {"newsletters": newsletters})


def newsletter_detail(request, newsletter_id):
    newsletter = Newsletter.objects.filter(id=newsletter_id).first()
    if newsletter is None:
        messages.error(request, all_messages["newsletter_not_existing"])
        return redirect("newsletter_overview")
    return render(request, "newsletter_detail.html", {"newsletter": newsletter})


@login_required
def add_newsletter(request):
    # Creating a newsletter notifies its subscribers, so only staff may do it.
    if not request.user.is_staff:
        messages.error(request, all_messages["not_authorized_to_visit"])
        return redirect("dashboard")
    if request.method == "POST":
        values = {field: (request.POST.get(field) or "").strip() for field in NEWSLETTER_FIELDS}
        if all(values.values()):
            newsletter = Newsletter.objects.create(
                title_de=values["title_de"],
                title_en=values["title_en"],
                content_de=clean_html(values["content_de"]),
                content_en=clean_html(values["content_en"]),
            )
            send_newsletter(request, newsletter)
            messages.success(request, all_messages["newsletter_created"])
            return redirect("newsletter_detail", newsletter.id)
        messages.error(request, all_messages["missing_required_inputs"])
    return render(request, "add_newsletter.html")


def get_newsletter_recipients():
    # Still limited to one account while the newsletter is being tested. To send it to every subscriber use:
    # User.objects.filter(is_active=True, usererweitert__newsletter=True)
    return User.objects.filter(username="Paul")


def send_newsletter(request, newsletter):
    # The notification (and its push message) carries the title only: the content is HTML and can be long.
    url = reverse("newsletter_detail", args=[newsletter.id])
    for user in get_newsletter_recipients():
        create_notification(
            request,
            notification_de=newsletter.title_de,
            notification_en=newsletter.title_en,
            user=user,
            url=url,
            newsletter=True,
        )
