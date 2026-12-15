"""Django login, sessions and admin are switched on, with a custom user model; the admin is
never reachable without a staff login, and the session and CSRF cookies are secure."""

from __future__ import annotations

import pytest
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client

pytestmark = [pytest.mark.fr("FR-001"), pytest.mark.django_db]

PASSWORD = "a-long-test-password-9x!"


def _user(username: str, *, staff: bool) -> object:
    return get_user_model().objects.create_user(
        username=username, password=PASSWORD, is_staff=staff
    )


def test_contrib_apps_are_installed() -> None:
    for app in ("admin", "auth", "contenttypes", "sessions", "messages", "staticfiles"):
        assert apps.is_installed(f"django.contrib.{app}")


def test_custom_user_model_lives_in_tenderscout_db() -> None:
    user_model = get_user_model()
    assert settings.AUTH_USER_MODEL == "tenderscout.User"
    assert user_model.__module__ == "tenderscout.db.models"
    assert user_model._meta.db_table == "app_user"


@pytest.mark.parametrize(
    "path", ["/admin/", "/admin/tenderscout/user/", "/admin/auth/group/"]
)
def test_admin_redirects_anonymous_users_to_login(client: Client, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 302
    assert response["Location"].startswith("/admin/login/")


def test_admin_refuses_a_signed_in_user_who_is_not_staff(client: Client) -> None:
    _user("viewer", staff=False)
    assert client.login(username="viewer", password=PASSWORD)
    response = client.get("/admin/")
    assert response.status_code == 302
    assert response["Location"].startswith("/admin/login/")


def test_admin_opens_for_staff(client: Client) -> None:
    _user("sysadmin", staff=True)
    assert client.login(username="sysadmin", password=PASSWORD)
    assert client.get("/admin/").status_code == 200


def test_login_page_renders_with_csrf_and_headers(client: Client) -> None:
    response = client.get("/admin/login/")
    assert response.status_code == 200
    assert b"csrfmiddlewaretoken" in response.content
    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert response["X-Frame-Options"] == "DENY"
    # same-origin, not no-referrer: browsers send "Origin: null" on a form POST under
    # no-referrer, and Django's CSRF check would then refuse every admin login.
    assert response["Referrer-Policy"] == "same-origin"


def test_login_sets_secure_http_only_cookies() -> None:
    client = Client(enforce_csrf_checks=True)
    _user("sysadmin", staff=True)
    page = client.get("/admin/login/")
    csrf = page.cookies[settings.CSRF_COOKIE_NAME]
    assert csrf["secure"] and csrf["httponly"]
    response = client.post(
        "/admin/login/?next=/admin/",
        {
            "username": "sysadmin",
            "password": PASSWORD,
            "csrfmiddlewaretoken": csrf.value,
        },
    )
    assert response.status_code == 302
    session = response.cookies[settings.SESSION_COOKIE_NAME]
    assert session["secure"]
    assert session["httponly"]
    assert session["samesite"] == "Lax"


def test_login_without_csrf_token_is_refused() -> None:
    client = Client(enforce_csrf_checks=True)
    _user("sysadmin", staff=True)
    response = client.post(
        "/admin/login/", {"username": "sysadmin", "password": PASSWORD}
    )
    assert response.status_code == 403


def test_session_settings() -> None:
    assert settings.SESSION_COOKIE_AGE <= 12 * 60 * 60
    assert settings.SESSION_EXPIRE_AT_BROWSER_CLOSE
    assert settings.CSRF_COOKIE_HTTPONLY
