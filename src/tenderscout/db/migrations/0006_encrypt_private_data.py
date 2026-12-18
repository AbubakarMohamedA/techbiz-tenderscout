# Written by hand for FR-048 (ADR 0052): seals our private data, and the rows that hold it already.
# With such rows, both directions need DATA_ENCRYPTION_KEY.

import json

from django.db import migrations, models
from django.db.models.functions import Cast
from django.db.models.lookups import StartsWith

import tenderscout.db.private
from common.crypto import cipher_from_settings
from tenderscout.db.private import private

BOOLEAN = models.BooleanField(blank=True, null=True)
TEXT = models.TextField(blank=True, null=True)
DATE = models.DateField(blank=True, null=True)
INTEGER = models.IntegerField(blank=True, null=True)
JSON = models.JSONField(blank=True, null=True)
NUMERIC = models.DecimalField(blank=True, decimal_places=2, max_digits=18, null=True)

MATCH_STATUSES = ("MET", "PARTIAL", "NOT_MET", "UNKNOWN", "NOT_APPLICABLE")
REGISTRATION_STATUSES = (
    "NOT_REGISTERED", "CALL_OPEN", "APPLIED", "REGISTERED", "REJECTED", "EXPIRED",
)  # fmt: skip

# model -> column -> the type it had, and what the field needs besides
COLUMNS = {
    "ComplianceItem": {
        "held": (BOOLEAN, {}),
        "number_value": (NUMERIC, {}),
        "text_value": (TEXT, {}),
        "issued_on": (DATE, {}),
        "valid_until": (DATE, {}),
    },
    "StaffProfile": {
        "role": (TEXT, {}),
        "highest_degree": (TEXT, {}),
        "years_experience": (INTEGER, {}),
        "certifications": (JSON, {}),
        "available": (BOOLEAN, {"default": True}),
    },
    "StaffCommitment": {
        "project": (TEXT, {}),
        "full_time": (BOOLEAN, {}),
        "start_date": (DATE, {}),
        "end_date": (DATE, {}),
    },
    "PeRegistration": {
        "category": (TEXT, {}),
        "status": (TEXT, {"allowed": REGISTRATION_STATUSES}),
        "applied_at": (DATE, {}),
        "valid_from": (DATE, {}),
        "valid_to": (DATE, {}),
        "notes": (TEXT, {}),
    },
    "EligibilityAssessment": {"summary": (TEXT, {})},
    "RequirementMatch": {
        "status": (TEXT, {"allowed": MATCH_STATUSES}),
        "explanation": (TEXT, {}),
    },
    "TenderScore": {"breakdown": (JSON, {})},
}
REGISTERS = ("compliance_item", "staff_profile", "staff_commitment", "pe_registration")
REGISTER_ALERTS = (
    "compliance_expiry", "compliance_date_missing", "compliance_tender_gap",
)  # fmt: skip
SEALED_IN_ALERTS = ("text", "key", "keys", "runs_out", "closes")
CHECKED = {
    "PeRegistration": ("pe_registration", REGISTRATION_STATUSES),
    "RequirementMatch": ("requirement_match", MATCH_STATUSES),
}


def _rewrite_columns(apps, change):
    """`change(text, purpose)` on every value, as PostgreSQL writes it: the columns are text now."""
    for name, columns in COLUMNS.items():
        rows = apps.get_model("tenderscout", name)._base_manager
        for column in columns:
            purpose = rows.model._meta.get_field(column).purpose
            found = rows.annotate(raw=Cast(column, models.TextField()))
            for pk, raw in found.exclude(raw=None).values_list("pk", "raw"):
                new = models.Value(change(raw, purpose), models.TextField())
                rows.filter(pk=pk).update(**{column: new})


def _rewrite_json(apps, change):
    logs = apps.get_model("tenderscout", "AuditLog")._base_manager
    for row in logs.filter(entity__in=REGISTERS, details__has_key="changes"):
        details = {
            k: change(v) if k == "changes" else v for k, v in row.details.items()
        }
        logs.filter(pk=row.pk).update(details=details)
    messages = apps.get_model("tenderscout", "Notification")._base_manager
    alerts = messages.filter(template__in=REGISTER_ALERTS, payload__isnull=False)
    for row in alerts:
        payload = {
            k: change(v) if isinstance(v, str | list) and k in SEALED_IN_ALERTS else v
            for k, v in row.payload.items()
        }
        messages.filter(pk=row.pk).update(payload=payload)


def encrypt(apps, schema_editor):
    _rewrite_columns(apps, lambda raw, at: cipher_from_settings().seal(raw, at))
    _rewrite_json(apps, private)


def decrypt(apps, schema_editor):
    _rewrite_columns(apps, lambda raw, at: cipher_from_settings().open(raw, at))
    _rewrite_json(apps, lambda value: json.loads(json.dumps(value)))


def _sealed_check(table):
    text = Cast(models.F("status"), models.TextField())
    return models.CheckConstraint(
        condition=StartsWith(text, models.Value("enc:v1:")),
        name=f"{table}_status_check",
    )


class Migration(migrations.Migration):
    dependencies = [
        ("tenderscout", "0005_method_checklists"),
    ]

    operations = [
        *(
            migrations.RemoveConstraint(model_name=name, name=f"{table}_status_check")
            for name, (table, _) in CHECKED.items()
        ),
        *(
            migrations.AlterField(
                model_name=name,
                name=column,
                field=tenderscout.db.private.EncryptedField(
                    base_field=base, blank=True, null=True, **extra
                ),
            )
            for name, columns in COLUMNS.items()
            for column, (base, extra) in columns.items()
        ),
        migrations.AlterField(
            model_name="auditlog",
            name="details",
            field=tenderscout.db.private.PrivateJSONField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="notification",
            name="payload",
            field=tenderscout.db.private.PrivateJSONField(blank=True, null=True),
        ),
        migrations.RunPython(encrypt, decrypt),
        *(
            migrations.AddConstraint(model_name=name, constraint=_sealed_check(table))
            for name, (table, _) in CHECKED.items()
        ),
    ]
