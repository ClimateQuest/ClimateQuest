from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from core import translated_queries
from core.all_messages import all_messages
from core.content_pages import language_urls, redirect_to_current_address
from core.content_wizard import ContentWizard
from core.overviews import order_label, order_options, selected_category
from utils.functions import clean_html, create_notification, has_visible_text

from .forms import FORUM_POST_FIELDS, ForumPostDetailsForm
from .models import Answer, Category, ForumPost

ORDER_BY_TITLE = "Titel"
ORDER_FIELDS = {ORDER_BY_TITLE: "title", "Ersteller": "creator__username"}
PUBLIC_ORDER_OPTIONS = {
    ORDER_BY_TITLE: _("Titel"),
    "Ersteller": _("Ersteller"),
    "Erstellt am": _("Erstellt am"),
}
PERSONAL_ORDER_OPTIONS = {
    "von mir erstellte Posts": _("von mir erstellte Posts"),
    "von mir beantwortete Posts": _("von mir beantwortete Posts"),
}


def _overview_context(request, forum_posts, ordered_by=ORDER_BY_TITLE, search_keyword=None, category=None):
    return {
        "forum_posts": forum_posts,
        "ordered_by": ordered_by,
        "ordered_by_label": order_label(ordered_by, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
        "order_options": order_options(request.user, PUBLIC_ORDER_OPTIONS, PERSONAL_ORDER_OPTIONS),
        "search_keyword": search_keyword,
        "category": category,
        "all_categories": Category.objects.order_by("pk"),
    }


def forum_overview(request):
    forum_posts = ForumPost.objects.select_related("creator", "category").prefetch_related("answers")

    if request.method != "POST":
        forum_posts = translated_queries.order_by(forum_posts, "title", "pk")
        return render(request, "./forum_overview.html", _overview_context(request, forum_posts))

    category = selected_category(Category, request.POST)
    if category is not None:
        forum_posts = forum_posts.filter(category=category)
    ordered_by = request.POST.get("order_by")
    search_keyword = request.POST.get("search_keyword")
    user = request.user if request.user.is_authenticated else None

    if ordered_by == "von mir erstellte Posts":
        forum_posts = forum_posts.filter(creator=user) if user else forum_posts.none()
        forum_posts = translated_queries.order_by(forum_posts, "title", "pk")
    elif ordered_by == "von mir beantwortete Posts":
        forum_posts = forum_posts.filter(answers__creator=user).distinct() if user else forum_posts.none()
        forum_posts = translated_queries.order_by(forum_posts, "title", "pk")
    elif ordered_by == "Erstellt am":
        if search_keyword:
            forum_posts = forum_posts.filter(date_time__icontains=search_keyword)
        forum_posts = forum_posts.order_by("-date_time", "pk")
    else:
        order_by = ORDER_FIELDS.get(ordered_by, "title")
        if search_keyword:
            forum_posts = translated_queries.contains(forum_posts, order_by, search_keyword)
        forum_posts = translated_queries.order_by(forum_posts, order_by, "pk")

    context = _overview_context(request, forum_posts, ordered_by, search_keyword, category)
    return render(request, "./forum_overview.html", context)


def _forum_post_wizard(request, post=None) -> ContentWizard:
    data = request.POST if request.method == "POST" else None
    initial = {"category": post.category_id} if post else None
    return ContentWizard.for_content(FORUM_POST_FIELDS, ForumPostDetailsForm(data, initial=initial), post, data)


def _save_forum_post(wizard: ContentWizard, post: ForumPost) -> ForumPost:
    wizard.save_translations(post)
    post.category = wizard.details_form.cleaned_data["category"]
    post.save()
    return post


@login_required
def add_forum_post(request):
    wizard = _forum_post_wizard(request)
    if request.method == "POST" and wizard.is_valid():
        post = _save_forum_post(wizard, ForumPost(creator=request.user))
        return redirect(post)
    return render(request, "./add_forum_post.html", {"wizard": wizard})


@login_required
def edit_forum_post(request, post_id):
    """The author can correct a post or add it in more languages."""
    post = ForumPost.objects.filter(id=post_id, creator=request.user).first()
    if post is None:
        messages.error(request, all_messages["post_not_found"])
        return redirect("forum_overview")
    wizard = _forum_post_wizard(request, post)
    if request.method == "POST" and wizard.is_valid():
        _save_forum_post(wizard, post)
        messages.success(request, all_messages["successfully_edited_post"])
        return redirect(post)
    return render(request, "./edit_forum_post.html", {"post": post, "wizard": wizard})


def post_detail(request, post_id, slug=None):
    post = ForumPost.objects.select_related("creator", "category").filter(id=post_id).first()
    if post is None:
        messages.error(request, all_messages["post_not_found"])
        return redirect("forum_overview")

    if response := redirect_to_current_address(request, post, slug):
        return response

    if request.method == "POST" and request.user.is_authenticated:
        if request.POST.get("is_truth") != "on":
            messages.error(request, all_messages["not_is_truth"])
            return redirect(post)
        content = clean_html(request.POST.get("content") or "")
        if not has_visible_text(content):
            messages.error(request, all_messages["missing_required_inputs"])
            return redirect(post)
        Answer.objects.create(content=content, creator=request.user, forum_post=post)
        create_notification(
            request=request,
            message=_("Deine Forumsfrage wurde beantwortet"),
            user=post.creator,
            url=reverse("post_detail", args=[post_id]),
        )
        return redirect(post)

    context = {
        "post": post,
        "answers": post.answers.select_related("creator").order_by("date_time", "id"),
        **language_urls(request, post),
    }
    return render(request, "./forum_detail.html", context)
