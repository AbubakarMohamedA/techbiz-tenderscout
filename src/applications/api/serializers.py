"""
Module name   : applications.api.serializers
Purpose       : Explicit input and output serializers for the applications API.
Description   : StrictInputSerializer refuses fields it does not declare, repeated query
                parameters and declared query parameters sent empty (DRF would otherwise treat
                `cursor=` as absent), so nothing unexpected reaches the service (3D §5.3.5 "Serializers";
                S3-SEC-07, S3-SEC-13). ListApplicationsQuery checks limit and cursor as the
                contract does (api/openapi.yaml). Output serializers list every field
                explicitly and are read-only; nothing is a ModelSerializer, there is no
                "__all__" or "exclude" (3D §7.4). Field names follow the contract (camelCase).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-02      Requirements : REQ-TBD
Unit tests    : tests/api/test_applications.py (IT-010..IT-020, IT-129)
Hard-coding approval : HC-001 (longest cursor 200 characters; page size from configuration)
Security notes: S3-SEC-07, S3-SEC-13, S3-API-07
Sample execute: ListApplicationsQuery(data=request.query_params, max_limit=100).is_valid(raise_exception=True)

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-13 | R25    | CR-0001   | CI run   | Empty query values are 422 "blank" (Schemathesis ST201)
"""

from __future__ import annotations

from typing import Any

from django.http import QueryDict
from rest_framework import serializers

from applications.domain import Application, ApplicationPage
from applications.services.page_cursor import MAX_CURSOR_LENGTH
from common.http import envelope_metadata


class StrictInputSerializer(serializers.Serializer[Any]):
    """Base for every input serializer: unknown or repeated fields are errors."""

    def to_internal_value(self, data: Any) -> Any:
        errors: dict[str, list[serializers.ErrorDetail]] = {}
        unknown = sorted(set(data) - set(self.fields))
        for name in unknown:
            errors[name] = [
                serializers.ErrorDetail("not allowed", code="unknown_field")
            ]
        if isinstance(data, QueryDict):
            for name in data:
                values = data.getlist(name)
                if len(values) > 1 and name not in errors:
                    errors[name] = [
                        serializers.ErrorDetail("repeated", code="repeated")
                    ]
                elif values == [""] and name not in errors:
                    errors[name] = [serializers.ErrorDetail("blank", code="blank")]
        if errors:
            raise serializers.ValidationError(errors)
        return super().to_internal_value(data)


class ListApplicationsQuery(StrictInputSerializer):
    limit = serializers.IntegerField(required=False, min_value=1)
    cursor = serializers.RegexField(
        r"^[A-Za-z0-9_-]+$", required=False, max_length=MAX_CURSOR_LENGTH
    )

    def __init__(self, *args: Any, max_limit: int, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # The ceiling comes from configuration (PAGE_SIZE_MAX), so the field is built here.
        self.fields["limit"] = serializers.IntegerField(
            required=False, min_value=1, max_value=max_limit
        )


class ApplicationOut(serializers.Serializer[Application]):
    id = serializers.CharField(source="reference", read_only=True)
    serviceName = serializers.CharField(source="service_name", read_only=True)  # noqa: N815
    status = serializers.CharField(read_only=True)
    submittedAt = serializers.SerializerMethodField()  # noqa: N815

    def get_submittedAt(self, obj: Application) -> str:  # noqa: N802
        iso = obj.submitted_at.isoformat(timespec="milliseconds")
        return iso.replace("+00:00", "Z")


def page_body(page: ApplicationPage) -> dict[str, Any]:
    """The contract's ApplicationPage: data, page, metadata."""
    return {
        "data": [ApplicationOut(item).data for item in page.items],
        "page": {"limit": page.limit, "nextCursor": page.next_cursor},
        "metadata": envelope_metadata(),
    }
