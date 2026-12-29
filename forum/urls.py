from django.urls import path

from .views import add_forum_post, edit_forum_post, forum_overview, post_detail

urlpatterns = [
    path("forum_overview/", forum_overview, name="forum_overview"),
    path("add_forum_post/", add_forum_post, name="add_forum_post"),
    path("post_detail/<int:post_id>/", post_detail, name="post_detail"),
    path("post_detail/<int:post_id>-<slug:slug>/", post_detail, name="post_detail_slug"),
    path("edit_forum_post/<int:post_id>/", edit_forum_post, name="edit_forum_post"),
]
