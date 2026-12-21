from django.urls import path

from .views import (
    activate,
    check_email,
    check_username,
    credit_view,
    get_block_data_settings,
    get_email_settings,
    get_newsletter_settings,
    login_view,
    logout_view,
    register_ios_device,
    register_view,
    resend_verification_email,
    reset_password,
    settings_view,
    statistics_view,
)

urlpatterns = [
    # Personals
    path("login/", login_view, name="login_view"),
    path("register/", register_view, name="register_view"),
    path("logout/", logout_view, name="logout_view"),
    path("settings/", settings_view, name="settings_view"),
    path("reset_password/", reset_password, name="reset_password"),
    path("credits/", credit_view, name="credit_view"),
    path("check-username/", check_username, name="check_username"),
    path("check-email/", check_email, name="check_email"),
    path("get_email_settings/", get_email_settings, name="get_email_settings"),
    path(
        "get_newsletter_settings/",
        get_newsletter_settings,
        name="get_newsletter_settings",
    ),
    path(
        "get_block_data_settings/",
        get_block_data_settings,
        name="get_block_data_settings",
    ),
    path("activate/<uidb64>/<token>/", activate, name="activate"),
    path(
        "resend_verification_email/",
        resend_verification_email,
        name="resend_verification_email",
    ),
    path("statistics/", statistics_view, name="statistics_view"),
    path("api/devices/ios/register/", register_ios_device, name="register_ios_device"),
]
