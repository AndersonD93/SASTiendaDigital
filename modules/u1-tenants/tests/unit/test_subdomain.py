"""Pruebas unitarias de la normalización/generación de subdominio (BR3.1/BR3.3)."""

from __future__ import annotations

import pytest
from u1_tenants.domain.errors import ValidationError
from u1_tenants.domain.subdomain import (
    candidate_for_attempt,
    is_valid_subdomain,
    normalize_slug,
)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Tienda Demo", "tienda-demo"),
        ("Café Bogotá", "cafe-bogota"),
        ("  Mi   Tienda!!  ", "mi-tienda"),
        ("ABC", "abc"),
    ],
)
def test_given_name_when_normalize_then_valid_slug(name, expected):
    slug = normalize_slug(name)
    assert slug == expected
    assert is_valid_subdomain(slug)


def test_given_empty_name_when_normalize_then_raises():
    with pytest.raises(ValidationError):
        normalize_slug("   ")


def test_given_reserved_word_name_when_normalize_then_not_reserved():
    slug = normalize_slug("api")
    assert is_valid_subdomain(slug)
    assert slug != "api"


def test_given_too_short_name_when_normalize_then_padded_to_valid():
    slug = normalize_slug("a")
    assert is_valid_subdomain(slug)
    assert len(slug) >= 3


def test_given_symbols_only_name_when_normalize_then_fallback_store():
    slug = normalize_slug("@@@")
    assert is_valid_subdomain(slug)


def test_candidate_for_attempt_zero_returns_base():
    assert candidate_for_attempt("demo", 0) == "demo"


def test_candidate_for_attempt_increments_suffix():
    assert candidate_for_attempt("demo", 1) == "demo-2"
    assert candidate_for_attempt("demo", 2) == "demo-3"


def test_candidate_for_attempt_negative_raises():
    with pytest.raises(ValidationError):
        candidate_for_attempt("demo", -1)


def test_candidate_for_attempt_trims_long_base():
    base = "a" * 63
    candidate = candidate_for_attempt(base, 1)
    assert len(candidate) <= 63
    assert candidate.endswith("-2")
