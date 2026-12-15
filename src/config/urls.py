"""Root URL configuration: the admin (staff login) and the health probes.

handler400/403/404/500 render RFC 9457 Problem Details for errors outside the admin pages.
"""

from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "TenderScout"
admin.site.site_title = "TenderScout"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", include("health.urls")),
]

handler400 = "common.problems.handler400"
handler403 = "common.problems.handler403"
handler404 = "common.problems.handler404"
handler500 = "common.problems.handler500"
