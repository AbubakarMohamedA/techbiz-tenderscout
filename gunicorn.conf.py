"""
Module name   : gunicorn.conf
Purpose       : Gunicorn (WSGI server) settings for every shared environment (3D §5.3.2, §5.3.8).
Description   : Binds to CITIZEN_API_BIND (default 0.0.0.0:8000). With CITIZEN_API_TLS_MODE=
                service, Gunicorn terminates TLS itself (certificate and key mounted from the
                secrets manager; TLS 1.2 minimum); with "proxy" the MCDA reverse proxy does,
                and only its address may set X-Forwarded-* (forwarded_allow_ips). Request line
                and header limits, worker timeout and keep-alive bound slow or oversized
                requests (S3-SEC-16; D-14 HC-009). No access log here: the service writes its
                own JSON access log (common.middleware). The Server header says "mcda-api"
                instead of the server name (3D §4.12 B-8).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 OPS-02      Requirements : REQ-TBD
Unit tests    : tools/build-release.sh --check (REL-01..REL-11)
Hard-coding approval : HC-009 (timeouts, request limits, worker count default)
Security notes: S3-SEC-16, S3-SEC-20, S3-SEC-26
Sample execute: gunicorn -c gunicorn.conf.py config.wsgi:application

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-12 | Project-Kits R06 | CR-0001 | Tests | Unit-test field: REL-10 added (no change to the settings)
2026-12-13 | Project-Kits R23 | CR-0001 | Tests | Unit-test field: REL-11 added (no change to the settings)
"""

import os
import ssl
from typing import Any

import gunicorn.http.wsgi

chdir = "src"
wsgi_app = "config.wsgi:application"
bind = [os.environ.get("CITIZEN_API_BIND", "0.0.0.0:8000")]
# D-14: HC-009 (size the worker count by load test)
workers = int(os.environ.get("CITIZEN_API_WORKERS", "4"))
timeout = 30  # D-14: HC-009 (whole request)
graceful_timeout = 30  # D-14: HC-009
keepalive = 5  # D-14: HC-009 (below the load balancer's idle timeout)
limit_request_line = 4094  # D-14: HC-009
limit_request_fields = 50  # D-14: HC-009
limit_request_field_size = 8190  # D-14: HC-009
accesslog = None
errorlog = "-"
loglevel = "warning"
proxy_protocol = False
control_socket_disable = True  # no runtime control socket (least privilege)
forwarded_allow_ips = os.environ.get("CITIZEN_API_TRUSTED_PROXY_IPS", "127.0.0.1")

if os.environ.get("CITIZEN_API_TLS_MODE") == "service":
    certfile = os.environ["CITIZEN_API_TLS_CERT_FILE"]
    keyfile = os.environ["CITIZEN_API_TLS_KEY_FILE"]

    def ssl_context(conf: Any, default_ssl_context_factory: Any) -> ssl.SSLContext:
        context: ssl.SSLContext = default_ssl_context_factory()
        context.minimum_version = ssl.TLSVersion.TLSv1_2  # S3-SEC-26
        return context


# No server software name in responses (3D §4.12 B-8).
gunicorn.http.wsgi.SERVER = "mcda-api"  # type: ignore[attr-defined]
