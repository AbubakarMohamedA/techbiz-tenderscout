"""Admin registration of the user model (Django's standard user screens)."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from tenderscout.db.models import User

admin.site.register(User, UserAdmin)
