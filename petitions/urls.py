from django.urls import path

from .views import add_petition, edit_petition, petition_detail, petition_update, petitions_overview

urlpatterns = [
    path("add_petition/", add_petition, name="add_petition"),
    path("petition_detail/<int:petition_id>/", petition_detail, name="petition_detail"),
    path("petition_detail/<int:petition_id>-<slug:slug>/", petition_detail, name="petition_detail_slug"),
    path("petitions_overview/", petitions_overview, name="petitions_overview"),
    path("edit_petition/<int:petition_id>/", edit_petition, name="edit_petition"),
    path("edit_petition/<int:petition_id>/update/", petition_update, name="add_petition_update"),
    path("edit_petition/<int:petition_id>/update/<int:update_id>/", petition_update, name="edit_petition_update"),
]
