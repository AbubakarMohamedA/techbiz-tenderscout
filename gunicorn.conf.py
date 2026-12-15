"""Gunicorn (WSGI server) settings for staging and production (blueprint §18).

Binds to TENDERSCOUT_BIND (default 0.0.0.0:8000). With TENDERSCOUT_TLS_MODE=service, Gunicorn
terminates TLS itself (certificate and key mounted as files; TLS 1.2 minimum); with "proxy" the
reverse proxy does, and only its address may set X-Forwarded-* (forwarded_allow_ips). Request
line and header limits, the worker timeout and keep-alive bound slow or oversized requests. No
access log here: the app writes its own JSON access log (common.middleware). The Server header
says "tenderscout" instead of the server software and version.

    gunicorn -c gunicorn.conf.py
"""

import os
import ssl
from typing import Any

import gunicorn.http.wsgi

chdir = "src"
wsgi_app = "config.wsgi:application"
bind = [os.environ.get("TENDERSCOUT_BIND", "0.0.0.0:8000")]
workers = int(os.environ.get("TENDERSCOUT_WORKERS", "2"))  # internal tool, few users
timeout = 30  # whole request
graceful_timeout = 30
keepalive = 5  # below the proxy's idle timeout
limit_request_line = 4094
limit_request_fields = 50
limit_request_field_size = 8190
accesslog = None
errorlog = "-"
loglevel = "warning"
proxy_protocol = False
control_socket_disable = True  # no runtime control socket (least privilege)
forwarded_allow_ips = os.environ.get("TENDERSCOUT_TRUSTED_PROXY_IPS", "127.0.0.1")

if os.environ.get("TENDERSCOUT_TLS_MODE") == "service":
    certfile = os.environ["TENDERSCOUT_TLS_CERT_FILE"]
    keyfile = os.environ["TENDERSCOUT_TLS_KEY_FILE"]

    def ssl_context(conf: Any, default_ssl_context_factory: Any) -> ssl.SSLContext:
        context: ssl.SSLContext = default_ssl_context_factory()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        return context


# No server software name or version in responses.
gunicorn.http.wsgi.SERVER = "tenderscout"
