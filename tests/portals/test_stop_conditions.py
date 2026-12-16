"""Stop conditions (§3.1 R4, §6.2.1): the run ends HALTED, the owner and the System Admin are
alerted, and the portal is not asked again."""

from __future__ import annotations

import contextlib

import pytest
from redis import Redis

from tenderscout.db.models import Notification
from tenderscout.portals.base import PortalStop, StopReason
from tenderscout.portals.browser import PortalBrowser
from tests.portals.conftest import Clock, Crawler
from tests.portals.site import Answer, Site, as_json, html, redirect

pytestmark = pytest.mark.fr("FR-008")

RECAPTCHA = '<div class="g-recaptcha" style="width:300px;height:70px">check</div>'
IMAGE_CAPTCHA = '<img src="/Captcha.png" alt="code" width="90" height="30">'


async def open_list(browser: PortalBrowser) -> None:
    await browser.goto("/tenders")
    await browser.goto("/more")  # never reached when the first page stops the run


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (html("Forbidden", 403), "BLOCKED: HTTP 403 from /tenders"),
        (html("Slow down", 429), "BLOCKED: HTTP 429 from /tenders"),
        (html(RECAPTCHA), "CAPTCHA: on /tenders"),
        (html(IMAGE_CAPTCHA), "CAPTCHA: on /tenders"),
        (html(RECAPTCHA, 503), "CAPTCHA: on /tenders"),
        (redirect("/login?next=/tenders"), "LOGIN_WALL: /login"),
        (html("Who are you?", 401), "LOGIN_WALL: HTTP 401 from /tenders"),
    ],
    ids=["403", "429", "captcha", "image", "captcha-503", "login", "401"],
)
def test_a_stop_condition_halts_the_run_and_alerts(  # noqa: PLR0913
    crawler: Crawler, site: Site, clock: Clock, answer: Answer, reason: str
) -> None:
    site.serve("/tenders", answer)
    site.serve("/login", html("<input type=password>"))

    row = crawler(open_list)

    assert (row.status, row.notes) == ("HALTED", reason)
    assert row.finished_at is not None
    assert site.count("/tenders") == 1  # no retry loop
    assert site.count("/more") == 0
    assert clock.back_off == []
    alerts = Notification.objects.order_by("id")
    assert [(a.channel, a.recipient) for a in alerts] == [
        ("telegram", "OWNER"),
        ("email", "SYSTEM_ADMIN"),
    ]
    for alert in alerts:
        assert (alert.template, alert.status) == ("portal_halted", "PENDING")
        assert alert.sent_at is None
        assert alert.payload == {"portal": "PPIP", "run_id": row.pk, "reason": reason}


@pytest.mark.parametrize("status", [403, 429])
def test_a_block_on_the_portals_api_halts_the_run(
    crawler: Crawler, site: Site, clock: Clock, status: int
) -> None:
    site.serve("/tenders", html("<script>fetch('/api/list')</script>"))
    site.serve("/api/list", as_json({"error": "blocked"}, status))
    row = crawler(open_list)
    assert row.status == "HALTED"
    assert row.notes == f"BLOCKED: HTTP {status} from /api/list"
    assert site.count("/api/list") == 1
    assert clock.back_off == []


def test_a_login_route_inside_the_app_halts_the_run(
    crawler: Crawler, site: Site
) -> None:
    site.serve("/tenders", html("<script>location.hash = '#/login'</script>"))
    assert crawler(open_list).status == "HALTED"


def test_a_block_elsewhere_does_not_halt_the_run(crawler: Crawler, site: Site) -> None:
    other = f"http://localhost:{site.port}/counter"  # another host to the browser
    site.serve("/counter", html("no", 403))
    site.serve("/logo.png", Answer(b"", 403, "image/png"))
    site.serve(
        "/tenders", html(f"<img src=/logo.png><script>fetch('{other}')</script>")
    )
    site.serve("/more", html("more"))
    assert crawler(open_list).status == "SUCCEEDED"
    assert site.count("/counter") == 1


def test_a_hidden_or_invisible_captcha_is_not_a_stop(
    crawler: Crawler, site: Site
) -> None:
    hidden = f'<div style="display:none">{RECAPTCHA}</div>'
    badge = '<iframe src="/recaptcha/anchor?size=invisible"></iframe>'
    site.serve("/recaptcha/anchor", html("badge"))
    site.serve("/tenders", html(hidden + badge))
    site.serve("/more", html('<a href="/login">Supplier log in</a>'))
    assert crawler(open_list).status == "SUCCEEDED"


def test_the_stop_holds_even_if_the_adapter_hides_it(
    crawler: Crawler, site: Site
) -> None:
    site.serve("/tenders", html("no", 403))

    async def stubborn(browser: PortalBrowser) -> None:
        for _ in range(3):
            with contextlib.suppress(Exception):
                await browser.goto("/tenders")

    row = crawler(stubborn)
    assert row.status == "HALTED"
    assert site.count("/tenders") == 1
    assert Notification.objects.count() == 2


def test_an_adapter_can_stop_for_a_changed_response_shape(
    crawler: Crawler, site: Site
) -> None:
    site.serve("/tenders", html("list"))

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tenders")
        raise PortalStop(StopReason.RESPONSE_SHAPE, "data[] is missing")

    row = crawler(work)
    assert row.status == "HALTED"
    assert row.notes == "RESPONSE_SHAPE: data[] is missing"


def test_a_halted_portal_is_free_for_the_catch_up_run(
    crawler: Crawler, site: Site, redis_client: Redis
) -> None:
    site.serve("/tenders", html("no", 403), html("list"))
    site.serve("/more", html("more"))
    assert crawler(open_list).status == "HALTED"
    assert redis_client.keys("*") == []
    assert crawler(open_list).status == "SUCCEEDED"


def test_another_site_is_never_opened(crawler: Crawler) -> None:
    async def work(browser: PortalBrowser) -> None:
        await browser.goto("https://example.invalid/")

    with pytest.raises(ValueError, match="another site"):
        crawler(work)
