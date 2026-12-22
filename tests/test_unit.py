from uuid import uuid4

from app.qr_code.service import generate_qr_slug
from app.resolver.router import DEDUP_WINDOW_SECONDS, SLUG_PATTERN, _is_duplicate_scan
from app.utils.url import validate_return_to


def test_validate_return_to():
    assert validate_return_to("/my-qrs") == "/my-qrs"
    assert validate_return_to("/create/dynamic?tab=1") == "/create/dynamic?tab=1"
    assert validate_return_to("//evil.com") == "/"
    assert validate_return_to("/\\evil.com") == "/"
    assert validate_return_to("https://evil.com") == "/"
    assert validate_return_to("/\r\nevil") == "/"
    assert validate_return_to("my-qrs") == "/"


def test_generate_qr_slug_matches_resolver_pattern():
    for _ in range(50):
        slug = generate_qr_slug()
        assert len(slug) == 8
        assert SLUG_PATTERN.fullmatch(slug) is not None


def test_slug_pattern_rejects_invalid_values():
    assert SLUG_PATTERN.fullmatch("aB3xK9mQ") is not None
    assert SLUG_PATTERN.fullmatch("a" * 25) is not None
    assert SLUG_PATTERN.fullmatch("") is None
    assert SLUG_PATTERN.fullmatch("a" * 26) is None
    assert SLUG_PATTERN.fullmatch("abc/def") is None
    assert SLUG_PATTERN.fullmatch("abc-def") is None
    assert SLUG_PATTERN.fullmatch("abc$123") is None


def test_is_duplicate_scan_window():
    qr_1 = uuid4()
    qr_2 = uuid4()
    client = "client-hash"

    assert _is_duplicate_scan(client, qr_1, now=100.0) is False
    assert _is_duplicate_scan(client, qr_1, now=100.0 + DEDUP_WINDOW_SECONDS - 0.1) is True
    assert _is_duplicate_scan(client, qr_2, now=102.0) is False
    assert _is_duplicate_scan("other-client", qr_1, now=102.0) is False
    assert _is_duplicate_scan(client, qr_1, now=100.0 + DEDUP_WINDOW_SECONDS) is False
