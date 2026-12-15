"""The Django app that owns every model and migration of the bot (app label "tenderscout")."""

from django.apps import AppConfig


class DbConfig(AppConfig):
    name = "tenderscout.db"
    label = "tenderscout"
    verbose_name = "TenderScout"
    default_auto_field = "django.db.models.BigAutoField"
