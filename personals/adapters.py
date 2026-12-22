import uuid

from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.contrib.auth.models import User
from django.http import HttpResponseRedirect

from core.all_messages import all_messages


class MySocialAccountAdapter(DefaultSocialAccountAdapter):
    def _extract_email(self, sociallogin):
        email = sociallogin.account.extra_data.get("email")
        return email if email else ""

    def _generate_uuid_username(self):
        return f"user-{uuid.uuid4().hex[:12]}"

    def _build_username(self):
        return self._generate_uuid_username()

    def pre_social_login(self, request, sociallogin):
        username = self._build_username()
        if User.objects.filter(username=username).exists():
            messages.error(request, all_messages["username_not_available"])
            raise ImmediateHttpResponse(HttpResponseRedirect("/personals/login/"))

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        user.username = self._build_username()
        email = self._extract_email(sociallogin)
        user.email = email if not User.objects.filter(email=email).exists() else ""
        return user
