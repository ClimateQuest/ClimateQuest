from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.all_messages import all_messages
from core.content_pages import language_urls, redirect_to_current_address
from core.content_wizard import ContentWizard
from core.i18n import translated_value, translations_of
from utils.functions import create_notification

from .forms import NEWSLETTER_FIELDS, NewsletterDetailsForm
from .models import Newsletter


def newsletter_overview(request):
    newsletters = Newsletter.objects.order_by("-created_at", "-pk")
    return render(request, "./newsletter_overview.html", {"newsletters": newsletters})


def newsletter_detail(request, newsletter_id, slug=None):
    newsletter = get_object_or_404(Newsletter, id=newsletter_id)
    if response := redirect_to_current_address(request, newsletter, slug):
        return response

    context = {"newsletter": newsletter, **language_urls(request, newsletter)}
    return render(request, "./newsletter_detail.html", context)


@login_required
def add_newsletter(request):
    if not request.user.is_staff:
        messages.error(request, all_messages["not_authorized_to_visit"])
        return redirect("dashboard")
    data = request.POST if request.method == "POST" else None
    wizard = ContentWizard.for_new(NEWSLETTER_FIELDS, NewsletterDetailsForm(data), data)
    if request.method == "POST" and wizard.is_valid():
        newsletter = Newsletter()
        wizard.save_translations(newsletter)
        newsletter.save()
        send_newsletter(request, newsletter)
        messages.success(request, all_messages["newsletter_created"])
        return redirect(newsletter)
    return render(request, "./add_newsletter.html", {"wizard": wizard})


def send_newsletter(request, newsletter: Newsletter) -> None:
    """Notify every subscriber; mail and push are in the subscriber's language (or the fallback language)."""
    url = reverse("newsletter_detail", args=[newsletter.id])
    titles = translations_of(newsletter, "title")
    content = translated_value(newsletter, "content")
    for user in User.objects.filter(usererweitert__newsletter=True, is_active=True).select_related("usererweitert"):
        create_notification(request, titles, user=user, url=url, newsletter=True, mail_message=content)
