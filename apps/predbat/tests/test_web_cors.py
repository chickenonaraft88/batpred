# -----------------------------------------------------------------------------
# Predbat Home Battery System
# Copyright Trefor Southwell 2026 - All Rights Reserved
# This application maybe used for personal use only and not for commercial use
# -----------------------------------------------------------------------------
# fmt off
# pylint: disable=consider-using-f-string
# pylint: disable=line-too-long

"""Tests for the opt-in CORS support on the /api/* JSON routes."""

import asyncio

from aiohttp import web as aiohttp_web
from aiohttp.test_utils import make_mocked_request

from web import WebInterface


async def _handler(request):
    """A stand-in route handler returning a fixed 200 response."""
    return aiohttp_web.Response(text="ok")


def _run_middleware(web_interface, method, path, origin=None):
    """Drive ``_cors_middleware`` directly against a mocked request, without booting a real server."""
    headers = {"Origin": origin} if origin else {}
    request = make_mocked_request(method, path, headers=headers)
    return asyncio.get_event_loop().run_until_complete(web_interface._cors_middleware(request, _handler))


def test_web_cors_normalize_origins(my_predbat):
    """``_normalize_cors_origins`` should accept a string, a comma list, a list, or none of the above."""
    failed = False
    print("**** Testing web CORS origin normalisation ****")

    cases = [
        (None, set()),
        ([], set()),
        ("", set()),
        ("http://localhost:5173", {"http://localhost:5173"}),
        ("http://localhost:5173/", {"http://localhost:5173"}),
        ("http://a.example, http://b.example", {"http://a.example", "http://b.example"}),
        (["http://a.example", "http://b.example/"], {"http://a.example", "http://b.example"}),
        ("*", {"*"}),
    ]
    for value, expected in cases:
        result = WebInterface._normalize_cors_origins(value)
        if result != expected:
            print("  ERROR: _normalize_cors_origins({!r}) returned {!r}, expected {!r}".format(value, result, expected))
            failed = True

    return failed


def test_web_cors_disabled_by_default(my_predbat):
    """With no ``web_cors_origins`` configured, /api/* responses must carry no CORS headers - today's behaviour."""
    failed = False
    print("**** Testing web CORS disabled by default ****")

    web_interface = WebInterface(my_predbat, web_port=5057)
    response = _run_middleware(web_interface, "GET", "/api/state", origin="http://localhost:5173")
    if "Access-Control-Allow-Origin" in response.headers:
        print("  ERROR: expected no CORS headers when web_cors_origins is unset")
        failed = True

    return failed


def test_web_cors_allowed_origin(my_predbat):
    """A configured origin should get its exact value echoed back on /api/* GET/POST responses."""
    failed = False
    print("**** Testing web CORS allowed origin ****")

    web_interface = WebInterface(my_predbat, web_port=5058, web_cors_origins=["http://localhost:5173"])
    response = _run_middleware(web_interface, "GET", "/api/plan_data", origin="http://localhost:5173")
    if response.headers.get("Access-Control-Allow-Origin") != "http://localhost:5173":
        print("  ERROR: expected Access-Control-Allow-Origin to echo the configured origin, got {!r}".format(response.headers.get("Access-Control-Allow-Origin")))
        failed = True
    if response.headers.get("Access-Control-Allow-Credentials") != "true":
        print("  ERROR: expected Access-Control-Allow-Credentials: true")
        failed = True

    return failed


def test_web_cors_disallowed_origin(my_predbat):
    """An origin not in ``web_cors_origins`` must not get CORS headers, even with the setting enabled."""
    failed = False
    print("**** Testing web CORS disallowed origin ****")

    web_interface = WebInterface(my_predbat, web_port=5059, web_cors_origins=["http://localhost:5173"])
    response = _run_middleware(web_interface, "GET", "/api/state", origin="http://evil.example")
    if "Access-Control-Allow-Origin" in response.headers:
        print("  ERROR: expected no CORS headers for an origin not in web_cors_origins")
        failed = True

    return failed


def test_web_cors_non_api_path_untouched(my_predbat):
    """CORS headers must only ever be added to /api/* routes, never the HTML dashboard pages."""
    failed = False
    print("**** Testing web CORS leaves non-API routes untouched ****")

    web_interface = WebInterface(my_predbat, web_port=5060, web_cors_origins=["*"])
    response = _run_middleware(web_interface, "GET", "/dash", origin="http://localhost:5173")
    if "Access-Control-Allow-Origin" in response.headers:
        print("  ERROR: expected no CORS headers on a non-API route")
        failed = True

    return failed


def test_web_cors_wildcard(my_predbat):
    """``web_cors_origins: "*"`` should allow any origin, echoing back the caller's actual Origin header."""
    failed = False
    print("**** Testing web CORS wildcard origin ****")

    web_interface = WebInterface(my_predbat, web_port=5061, web_cors_origins="*")
    response = _run_middleware(web_interface, "GET", "/api/state", origin="http://anywhere.example")
    if response.headers.get("Access-Control-Allow-Origin") != "http://anywhere.example":
        print("  ERROR: expected the wildcard config to echo back the caller's origin")
        failed = True

    return failed


def test_web_cors_preflight(my_predbat):
    """An OPTIONS preflight for an allowed origin should get a 204 with CORS headers and skip the real handler."""
    failed = False
    print("**** Testing web CORS OPTIONS preflight ****")

    web_interface = WebInterface(my_predbat, web_port=5062, web_cors_origins=["http://localhost:5173"])

    allowed = _run_middleware(web_interface, "OPTIONS", "/api/state", origin="http://localhost:5173")
    if allowed.status != 204:
        print("  ERROR: expected 204 for an allowed preflight, got {}".format(allowed.status))
        failed = True
    if allowed.headers.get("Access-Control-Allow-Origin") != "http://localhost:5173":
        print("  ERROR: expected the preflight response to carry Access-Control-Allow-Origin")
        failed = True

    disallowed = _run_middleware(web_interface, "OPTIONS", "/api/state", origin="http://evil.example")
    if disallowed.status != 403:
        print("  ERROR: expected 403 for a disallowed preflight, got {}".format(disallowed.status))
        failed = True

    return failed
