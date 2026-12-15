"""Models of the bot. FR-001 adds only the user model; the blueprint §7 tables come in FR-002.

A custom user model is set from the start because Django cannot switch to one later without
rebuilding the authentication tables. It adds nothing yet: roles (§2.3) and organisation login
(§16, SSO) are later FRs.
"""

from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """A person who signs in to the admin or, from R2, the dashboard."""

    class Meta(AbstractUser.Meta):
        db_table = "app_user"
        swappable = "AUTH_USER_MODEL"
