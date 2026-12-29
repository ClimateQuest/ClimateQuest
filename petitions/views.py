from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from core import translated_queries
from core.all_messages import all_messages
from core.content_pages import language_urls, redirect_to_current_address
from core.content_wizard import ContentWizard
from core.i18n import escaped_translation
from core.overviews import order_label, order_options, selected_category
from utils.functions import create_notification, parse_id

from .forms import PETITION_FIELDS, UPDATE_FIELDS, GoalForm, PetitionDetailsForm, UpdateDetailsForm
from .models import Answer, Category, Comment, Petition, Update

ORDER_BY_TITLE = "Titel"
ORDER_FIELDS = {ORDER_BY_TITLE: "title", "Ersteller": "creator__username"}
PUBLIC_ORDER_OPTIONS = {
    ORDER_BY_TITLE: _("Titel"),
    "Ersteller": _("Ersteller"),
    "Erstellt am": _("Erstellt am"),
    "Unterschriften": _("Unterschriften"),
}
PERSONAL_ORDER_OPTIONS = {
    "von mir erstellte Petitionen": _("von mir erstellte Petitionen"),
    "von mir unterschriebene Petitionen": _("von mir unterschriebene Petitionen"),
}


def _petition_wizard(request, petition=None) -> ContentWizard:
    data = request.POST if request.method == "POST" else None
    initial = {"goal": petition.goal, "category": petition.category_id} if petition else None
    return ContentWizard.for_content(PETITION_FIELDS, PetitionDetailsForm(data, initial=initial), petition, data)


def _save_petition(wizard: ContentWizard, petition: Petition) -> Petition:
    wizard.save_translations(petition)
    petition.goal = wizard.details_form.cleaned_data["goal"]
    petition.category = wizard.details_form.cleaned_data["category"]
    petition.save()
    return petition


@login_required
def add_petition(request):
    wizard = _petition_wizard(request)
    if request.method == "POST" and wizard.is_valid():
        petition = _save_petition(wizard, Petition(creator=request.user))
        messages.success(request, all_messages["petition_added"])
        return redirect(petition)
    return render(request, "./add_petition.html", {"wizard": wizard})


def _toggle_signature(request, petition):
    if petition.signs.filter(id=request.user.id).exists():
        petition.signs.remove(request.user)
        messages.success(request, all_messages["petition_unsigned"])
    else:
        petition.signs.add(request.user)
        messages.success(request, all_messages["petition_signed"])


def _comment(request, petition):
    text = (request.POST.get("comment") or "").strip()
    if not text:
        messages.error(request, all_messages["missing_required_inputs"])
        return
    petition.comments.add(Comment.objects.create(comment=text, user=request.user))
    messages.success(request, all_messages["successfully_asked_comment"])


def _answer_comment(request, petition):
    comment = petition.comments.filter(id=parse_id(request.POST.get("comment_id"))).first()
    if comment is None:
        messages.error(request, all_messages["internal_error"])
        return
    text = (request.POST.get("answer") or "").strip()
    if not text:
        messages.error(request, all_messages["missing_required_inputs"])
        return
    comment.answers.add(Answer.objects.create(answer=text, user=request.user))
    messages.success(request, all_messages["successfully_answered_comment"])


PETITION_ACTIONS = {"sign": _toggle_signature, "add_comment": _comment, "answer_comment": _answer_comment}


def petition_detail(request, petition_id, slug=None):
    petition = (
        Petition.objects.select_related("creator", "category")
        .prefetch_related("signs", "updates", "comments__user", "comments__answers__user")
        .filter(id=petition_id)
        .first()
    )
    if petition is None:
        messages.error(request, all_messages["petition_not_found"])
        return redirect("petitions_overview")

    if response := redirect_to_current_address(request, petition, slug):
        return response

    if request.method == "POST" and request.user.is_authenticated:
        for button, handler in PETITION_ACTIONS.items():
            if button in request.POST:
                handler(request, petition)
                return redirect(petition)
    context = {"petition": petition, **language_urls(request, petition)}
    return render(request, "./petition_detail.html", context)


def _notify_signers(request, petition, message):
    url = reverse("petition_detail", args=(petition.id,))
    for user in petition.signs.all():
        create_notification(request, message, user, url)


def _owned_petition(request, petition_id):
    """The petition if the current user created it; otherwise None after flashing why."""
    petition = Petition.objects.filter(id=petition_id).first()
    if petition is None:
        messages.error(request, all_messages["petition_not_found"])
    elif request.user != petition.creator:
        messages.error(request, all_messages["not_authorized_to_visit"])
        return None
    return petition


def _change_goal(request, petition):
    form = GoalForm(request.POST)
    if not form.is_valid():
        for error in form.errors["goal"]:
            messages.error(request, error)
        return
    petition.goal = form.cleaned_data["goal"]
    petition.save(update_fields=["goal"])
    messages.success(request, all_messages["successfully_updated_goal"])


def _toggle_success(request, petition):
    petition.success = not petition.success
    petition.save(update_fields=["success"])
    if petition.success:
        messages.success(request, all_messages["added_success"])
        message = _("Die Petition {petition}, die du unterschrieben hast, war erfolgreich!")
    else:
        messages.error(request, all_messages["removed_success"])
        message = _("Von der Petition {petition}, die du unterschrieben hast, wurde der Erfolg gelöscht!")
    _notify_signers(request, petition, format_lazy(message, petition=escaped_translation(petition, "title")))


EDIT_ACTIONS = {"change_goal": _change_goal, "success": _toggle_success}


@login_required
def edit_petition(request, petition_id):
    petition = _owned_petition(request, petition_id)
    if petition is None:
        return redirect("petitions_overview")

    if request.method == "POST":
        for button, handler in EDIT_ACTIONS.items():
            if button in request.POST:
                handler(request, petition)
                return redirect("edit_petition", petition_id)
    wizard = _petition_wizard(request, petition)
    if request.method == "POST" and wizard.is_valid():
        _save_petition(wizard, petition)
        messages.success(request, all_messages["successfully_edited_petition"])
        return redirect(petition)
    return render(request, "./edit_petition.html", {"petition": petition, "wizard": wizard})


@login_required
def petition_update(request, petition_id, update_id=None):
    """Add an update to a petition (``update_id`` None) or edit one of its updates, e.g. to add a language."""
    petition = _owned_petition(request, petition_id)
    if petition is None:
        return redirect("petitions_overview")
    update = get_object_or_404(petition.updates, id=update_id) if update_id else None

    data = request.POST if request.method == "POST" else None
    wizard = ContentWizard.for_content(UPDATE_FIELDS, UpdateDetailsForm(data), update, data)
    if request.method == "POST" and wizard.is_valid():
        is_new = update is None
        update = update or Update()
        wizard.save_translations(update)
        update.save()
        if is_new:
            petition.updates.add(update)
            message = _("Der Petition {petition}, die du unterschrieben hast, wurde ein Update hinzugefügt!")
            _notify_signers(request, petition, format_lazy(message, petition=escaped_translation(petition, "title")))
        messages.success(request, all_messages["successfully_saved_update"])
        return redirect(petition)
    return render(request, "./petition_update.html", {"petition": petition, "update": update, "wizard": wizard})


def _overview_context(request, petitions, ordered_by=ORDER_BY_TITLE, **filters):
    return {
        "petitions": petitions,
        "ordered_by": ordered_by,
        "ordered_by_label": order_label(ordered_by, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
        "order_options": order_options(request.user, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
        "category": filters.get("category"),
        "search_keyword": filters.get("search_keyword"),
        "success_visible": filters.get("success_visible", False),
        "all_categories": Category.objects.order_by("pk"),
    }


def petitions_overview(request):
    petitions = Petition.objects.select_related("creator", "category").prefetch_related("signs")

    if request.method != "POST":
        petitions = translated_queries.order_by(petitions.filter(success=False), "title", "pk")
        return render(request, "./petitions_overview.html", _overview_context(request, petitions))

    success_visible = request.POST.get("success_visible") == "on"
    if not success_visible:
        petitions = petitions.filter(success=False)
    category = selected_category(Category, request.POST)
    if category is not None:
        petitions = petitions.filter(category=category)
    ordered_by = request.POST.get("order_by")
    search_keyword = request.POST.get("search_keyword")
    user = request.user if request.user.is_authenticated else None

    if ordered_by == "von mir erstellte Petitionen":
        petitions = translated_queries.order_by(
            petitions.filter(creator=user) if user else petitions.none(), "title", "pk"
        )
    elif ordered_by == "von mir unterschriebene Petitionen":
        petitions = translated_queries.order_by(
            petitions.filter(signs=user) if user else petitions.none(), "title", "pk"
        )
    elif ordered_by == "Erstellt am":
        if search_keyword:
            petitions = petitions.filter(created_at__icontains=search_keyword)
        petitions = petitions.order_by("-created_at", "pk")
    elif ordered_by == "Unterschriften":
        petitions = petitions.annotate(num_signs=Count("signs", distinct=True))
        if search_keyword:
            try:
                search_keyword = int(search_keyword)
            except ValueError:
                messages.error(request, all_messages["signs_search_keyword_not_a_number"])
                return redirect("petitions_overview")
            petitions = petitions.filter(num_signs__icontains=search_keyword)
        petitions = petitions.order_by("-num_signs", "pk")
    else:
        order_by = ORDER_FIELDS.get(ordered_by, "title")
        if search_keyword:
            petitions = translated_queries.contains(petitions, order_by, search_keyword)
        petitions = translated_queries.order_by(petitions, order_by, "pk")

    context = _overview_context(
        request,
        petitions,
        ordered_by,
        category=category,
        search_keyword=search_keyword,
        success_visible=success_visible,
    )
    return render(request, "./petitions_overview.html", context)
