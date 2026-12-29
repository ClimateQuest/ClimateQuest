from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import HttpResponsePermanentRedirect
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.translation import gettext_lazy as _

from core import translated_queries
from core.all_messages import all_messages
from core.content_wizard import ContentWizard
from core.context_processors import SITE_URL
from core.overviews import order_label, order_options, selected_category
from utils.functions import parse_id

from .forms import ARTIKEL_FIELDS, ArtikelDetailsForm
from .models import Answer, Artikel, Category, Comment

ORDER_BY_NAME = "Name"
PUBLIC_ORDER_OPTIONS = {
    ORDER_BY_NAME: _("Name"),
    "Ersteller": _("Ersteller"),
    "Zuletzt bearbeitet": _("Zuletzt bearbeitet"),
    "Likes": _("Likes"),
}
PERSONAL_ORDER_OPTIONS = {
    "von mir erstellte Artikel": _("von mir erstellte Artikel"),
    "von mir gelikte Artikel": _("von mir gelikte Artikel"),
}


def _overview_context(request, artikel, ordered_by=ORDER_BY_NAME, search_keyword=None, category=None):
    return {
        "artikel": artikel,
        "ordered_by": ordered_by,
        "ordered_by_label": order_label(ordered_by, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
        "order_options": order_options(request.user, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
        "search_keyword": search_keyword,
        "category": category,
        "all_categories": Category.objects.order_by("pk"),
    }


def artikel_overview(request):
    all_artikel = (
        Artikel.objects.select_related("creator", "category")
        .prefetch_related("like")
        .annotate(num_likes=Count("like", distinct=True))
    )
    if request.method != "POST":
        return render(
            request,
            "artikel_overview.html",
            _overview_context(request, translated_queries.order_by(all_artikel, "name", "pk")),
        )

    category = selected_category(Category, request.POST)
    if category is not None:
        all_artikel = all_artikel.filter(category=category)
    ordered_by = request.POST.get("order_by")
    search_keyword = request.POST.get("search_keyword")
    user = request.user if request.user.is_authenticated else None

    if ordered_by == "von mir erstellte Artikel":
        artikel = all_artikel.filter(creator=user) if user else all_artikel.none()
        artikel = translated_queries.order_by(artikel, "name", "pk")
    elif ordered_by == "von mir gelikte Artikel":
        artikel = all_artikel.filter(like=user) if user else all_artikel.none()
        artikel = translated_queries.order_by(artikel, "name", "pk")
    elif ordered_by == "Zuletzt bearbeitet":
        if search_keyword:
            all_artikel = all_artikel.filter(updated_at__icontains=search_keyword)
        artikel = all_artikel.order_by("-updated_at", "pk")
    elif ordered_by == "Likes":
        if search_keyword:
            try:
                search_keyword = int(search_keyword)
            except ValueError:
                messages.error(request, all_messages["likes_search_keyword_not_a_number"])
                return redirect("artikel_overview")
            all_artikel = all_artikel.filter(num_likes__icontains=search_keyword)
        artikel = all_artikel.order_by("-num_likes", "pk")
    else:
        order_by = "creator__username" if ordered_by == "Ersteller" else "name"
        if search_keyword:
            all_artikel = translated_queries.contains(all_artikel, order_by, search_keyword)
        artikel = translated_queries.order_by(all_artikel, order_by, "pk")

    return render(
        request, "artikel_overview.html", _overview_context(request, artikel, ordered_by, search_keyword, category)
    )


def _artikel_wizard(request, artikel=None) -> ContentWizard:
    data = request.POST if request.method == "POST" else None
    initial = {"category": artikel.category_id} if artikel else None
    return ContentWizard.for_content(ARTIKEL_FIELDS, ArtikelDetailsForm(data, initial=initial), artikel, data)


def _save_artikel(wizard: ContentWizard, artikel: Artikel) -> Artikel:
    wizard.save_translations(artikel)
    artikel.category = wizard.details_form.cleaned_data["category"]
    artikel.save()
    return artikel


@login_required
def add_artikel(request):
    wizard = _artikel_wizard(request)
    if request.method == "POST" and wizard.is_valid():
        artikel = _save_artikel(wizard, Artikel(creator=request.user))
        messages.success(request, all_messages["successfully_created_artikel"])
        return redirect(artikel)
    return render(request, "add_artikel.html", {"wizard": wizard})


@login_required
def edit_artikel(request, artikel_id):
    artikel = Artikel.objects.filter(id=artikel_id).first()
    if artikel is None:
        messages.error(request, all_messages["artikel_not_existing"])
        return redirect("artikel_overview")
    if artikel.creator != request.user:
        messages.error(request, all_messages["not_authorized_to_visit"])
        return redirect(artikel)

    if request.method == "POST" and "delete_artikel" in request.POST:
        artikel.delete()
        messages.success(request, all_messages["successfully_deleted_artikel"])
        return redirect("artikel_overview")
    wizard = _artikel_wizard(request, artikel)
    if request.method == "POST" and wizard.is_valid():
        _save_artikel(wizard, artikel)
        messages.success(request, all_messages["successfully_edited_artikel"])
        return redirect(artikel)
    return render(request, "edit_artikel.html", {"artikel": artikel, "wizard": wizard})


def _comment_on_artikel(request, artikel):
    text = (request.POST.get("comment") or "").strip()
    if not text:
        messages.error(request, all_messages["missing_required_inputs"])
        return
    artikel.comments.add(Comment.objects.create(comment=text, user=request.user))
    messages.success(request, all_messages["successfully_asked_comment"])


def _answer_comment(request, artikel):
    comment = artikel.comments.filter(id=parse_id(request.POST.get("comment_id"))).first()
    if comment is None:
        messages.error(request, all_messages["internal_error"])
        return
    text = (request.POST.get("answer") or "").strip()
    if not text:
        messages.error(request, all_messages["missing_required_inputs"])
        return
    comment.answers.add(Answer.objects.create(answer=text, user=request.user))
    messages.success(request, all_messages["successfully_answered_comment"])


def _toggle_verified(request, artikel):
    if artikel.verified:
        artikel.verified = False
        messages.success(request, all_messages["successfully_unverified_article"])
    else:
        artikel.blocked = False
        artikel.verified = True
        messages.success(request, all_messages["successfully_verified_article"])
    artikel.save()


def _toggle_blocked(request, artikel):
    if artikel.blocked:
        artikel.blocked = False
        messages.success(request, all_messages["successfully_unblocked_article"])
    else:
        block_message = (request.POST.get("block_msg") or "").strip() or None  # None: the generic message is shown
        if block_message and len(block_message) > Artikel._meta.get_field("msg_if_wrong").max_length:
            messages.error(request, all_messages["too_long_input"])
            return
        artikel.verified = False
        artikel.msg_if_wrong = block_message
        artikel.blocked = True
        messages.success(request, all_messages["successfully_blocked_article"])
    artikel.save()


def _language_urls(request, artikel):
    """Canonical and hreflang addresses: the words in the address differ between the languages."""
    alternates = {}
    for code, _name in settings.LANGUAGES:
        with translation.override(code):
            alternates[code] = f"{SITE_URL}/{code}{artikel.get_absolute_url()}"
    return {
        "canonical_url": alternates[request.LANGUAGE_CODE],
        "alternate_urls": alternates,
        "x_default_url": alternates[settings.LANGUAGE_CODE],
    }


def artikel_detail(request, artikel_id, slug=None):
    artikel = (
        Artikel.objects.select_related("creator", "category")
        .prefetch_related("comments__user", "comments__answers__user")
        .filter(id=artikel_id)
        .first()
    )
    if artikel is None:
        messages.error(request, all_messages["artikel_not_existing"])
        return redirect("artikel_overview")

    # Old addresses without words and outdated titles move permanently to the current address.
    if request.method in ("GET", "HEAD") and (slug or "") != artikel.slug:
        query = request.META.get("QUERY_STRING", "")
        suffix = f"?{query}" if query else ""
        return HttpResponsePermanentRedirect(f"/{request.LANGUAGE_CODE}{artikel.get_absolute_url()}{suffix}")

    if request.method == "POST" and request.user.is_authenticated:
        post = request.POST
        handler = None
        if "add_comment" in post:
            handler = _comment_on_artikel
        elif "answer_comment" in post:
            handler = _answer_comment
        elif request.user.is_staff and "verify" in post:
            handler = _toggle_verified
        elif request.user.is_staff and "block" in post:
            handler = _toggle_blocked
        if handler:
            handler(request, artikel)
            return redirect(artikel)

    has_liked = request.user.is_authenticated and artikel.like.filter(id=request.user.id).exists()
    context = {"artikel": artikel, "has_liked": has_liked, **_language_urls(request, artikel)}
    return render(request, "artikel_detail.html", context)


@login_required
def add_like(request, artikel_id):
    artikel = Artikel.objects.filter(id=artikel_id).first()
    if artikel is None:
        messages.error(request, all_messages["artikel_not_existing"])
        return redirect("artikel_overview")
    if request.user == artikel.creator:
        messages.error(request, all_messages["not_allowed_to_like_own_article"])
    elif artikel.like.filter(id=request.user.id).exists():
        artikel.like.remove(request.user)
        messages.success(request, all_messages["successfully_removed_like"])
    else:
        artikel.like.add(request.user)
        messages.success(request, all_messages["successfully_added_like"])
    return redirect(artikel)
