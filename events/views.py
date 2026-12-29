from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from core import translated_queries
from core.all_messages import all_messages
from core.content_pages import language_urls, redirect_to_current_address
from core.content_wizard import ContentWizard
from core.i18n import escaped_translation
from core.overviews import order_label, order_options
from utils.functions import create_notification, parse_id

from .forms import EVENT_FIELDS, EventDetailsForm
from .models import Answer, Event, Question

ORDER_FIELDS = {
    "Name": "name",
    "Datum": "date_time",
    "Dauer": "duration",
    "Adresse": "adress",
    "Ersteller": "creator__username",
}
PUBLIC_ORDER_OPTIONS = {
    "Name": _("Name"),
    "Datum": _("Datum"),
    "Dauer": _("Dauer"),
    "Adresse": _("Adresse"),
    "Ersteller": _("Ersteller"),
    "Teilnehmeranzahl": _("Teilnehmeranzahl"),
}
PERSONAL_ORDER_OPTIONS = {
    "von mir erstellte Events": _("von mir erstellte Events"),
    "Events, bei denen ich Teilnehmer bin": _("Events, bei denen ich Teilnehmer bin"),
}


def events_overview(request):
    ordered_by, search_keyword, past_events_visible = "Name", None, False
    events = Event.objects.select_related("creator").prefetch_related("participants")

    if request.method == "POST":
        ordered_by = request.POST.get("order_by")
        search_keyword = request.POST.get("search_keyword")
        past_events_visible = request.POST.get("past_events_visible") == "on"
        if not past_events_visible:
            events = events.filter(date_time__gte=timezone.now())
        user = request.user if request.user.is_authenticated else None

        if ordered_by == "Teilnehmeranzahl":
            events = events.annotate(num_participants=Count("participants", distinct=True))
            if search_keyword:
                try:
                    search_keyword = int(search_keyword)
                except ValueError:
                    messages.error(request, all_messages["teilnehmeranzahl_search_keyword_not_a_number"])
                    return redirect("events_overview")
                events = events.filter(num_participants__icontains=search_keyword)
            events = events.order_by("-num_participants", "pk")
        elif ordered_by == "von mir erstellte Events":
            events = translated_queries.order_by(events.filter(creator=user) if user else events.none(), "name", "pk")
        elif ordered_by == "Events, bei denen ich Teilnehmer bin":
            mine = events.filter(participants=user) if user else events.none()
            events = translated_queries.order_by(mine, "name", "pk")
        else:
            order_by = ORDER_FIELDS.get(ordered_by, "name")
            if search_keyword:
                events = translated_queries.contains(events, order_by, search_keyword)
            events = translated_queries.order_by(events, order_by, "pk")
    else:
        events = translated_queries.order_by(events.filter(date_time__gte=timezone.now()), "name", "pk")

    return render(
        request,
        "./events_overview.html",
        {
            "ordered_by": ordered_by,
            "ordered_by_label": order_label(ordered_by, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
            "order_options": order_options(request.user, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
            "search_keyword": search_keyword,
            "past_events_visible": past_events_visible,
            "events": events,
        },
    )


def _toggle_participation(request, event):
    if request.user == event.creator:
        messages.success(request, all_messages["event__user_is_creator"])
    elif event.participants.filter(id=request.user.id).exists():
        event.participants.remove(request.user)
        messages.success(request, all_messages["left_event"])
    else:
        event.participants.add(request.user)
        messages.success(request, all_messages["joined_event"])


def _ask_question(request, event):
    text = (request.POST.get("question") or "").strip()
    if not text:
        messages.error(request, all_messages["missing_required_inputs"])
        return
    event.questions.add(Question.objects.create(question=text, user=request.user))
    messages.success(request, all_messages["successfully_asked_question"])


def _answer_question(request, event):
    question = event.questions.filter(id=parse_id(request.POST.get("question_id"))).first()
    if question is None:
        messages.error(request, all_messages["internal_error"])
        return
    text = (request.POST.get("answer") or "").strip()
    if not text:
        messages.error(request, all_messages["missing_required_inputs"])
        return
    question.answers.add(Answer.objects.create(answer=text, user=request.user))
    messages.success(request, all_messages["successfully_answered_question"])


EVENT_ACTIONS = {
    "become_member": _toggle_participation,
    "ask_question": _ask_question,
    "answer_question": _answer_question,
}


def event_detail(request, event_id, slug=None):
    event = (
        Event.objects.select_related("creator")
        .prefetch_related("participants", "questions__user", "questions__answers__user")
        .filter(id=event_id)
        .first()
    )
    if event is None:
        messages.error(request, all_messages["event_not_existing"])
        return redirect("events_overview")

    if response := redirect_to_current_address(request, event, slug):
        return response

    if request.method == "POST" and request.user.is_authenticated:
        for button, handler in EVENT_ACTIONS.items():
            if button in request.POST:
                handler(request, event)
                return redirect(event)
    context = {"event": event, "long_excerpt": event.excerpt(300), **language_urls(request, event)}
    return render(request, "./event_detail.html", context)


def _event_wizard(request, event=None) -> ContentWizard:
    data = request.POST if request.method == "POST" else None
    initial = {"date_time": event.date_time, "duration": event.duration, "adress": event.adress} if event else None
    return ContentWizard.for_content(EVENT_FIELDS, EventDetailsForm(data, initial=initial), event, data)


def _save_event(wizard: ContentWizard, event: Event) -> Event:
    wizard.save_translations(event)
    for field in ("date_time", "duration", "adress"):
        setattr(event, field, wizard.details_form.cleaned_data[field])
    event.save()
    return event


@login_required
def add_event(request):
    wizard = _event_wizard(request)
    if request.method == "POST" and wizard.is_valid():
        event = _save_event(wizard, Event(creator=request.user))
        messages.success(request, all_messages["successfully_created_event"])
        return redirect(event)
    return render(request, "./add_event.html", {"wizard": wizard})


def _notify_participants(request, event, message, url):
    for participant in event.participants.all():
        create_notification(request, message, participant, url=url)


@login_required
def edit_event(request, event_id):
    event = Event.objects.filter(id=event_id).first()
    if event is None:
        messages.error(request, all_messages["event_not_existing"])
        return redirect("events_overview")
    if request.user != event.creator:
        messages.error(request, all_messages["not_authorized_to_visit"])
        return redirect("events_overview")

    if request.method == "POST" and "delete" in request.POST:
        _notify_participants(
            request,
            event,
            format_lazy(
                _("Das Event {event}, bei dem du Teilnehmer bist, wurde gelöscht"),
                event=escaped_translation(event, "name"),
            ),
            reverse("events_overview"),
        )
        event.delete()
        messages.success(request, all_messages["successfully_deleted_event"])
        return redirect("events_overview")
    wizard = _event_wizard(request, event)
    if request.method == "POST" and wizard.is_valid():
        _save_event(wizard, event)
        _notify_participants(
            request,
            event,
            format_lazy(
                _("Ein Event, bei dem du Teilnehmer bist und das jetzt {event} heißt, wurde bearbeitet."),
                event=escaped_translation(event, "name"),
            ),
            reverse("event_detail", args=[event_id]),
        )
        messages.success(request, all_messages["successfully_edited_event"])
        return redirect(event)
    return render(request, "./edit_event.html", {"event": event, "wizard": wizard})
