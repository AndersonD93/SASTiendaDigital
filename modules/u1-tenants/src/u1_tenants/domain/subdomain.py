"""Normalización y generación de candidatos de subdominio (BR3.1 / BR3.3).

El subdominio se deriva del nombre comercial como un slug normalizado:
minúsculas, alfanumérico y guiones, sin espacios/acentos/caracteres especiales,
longitud 3..63, sin palabras reservadas y con el patrón de etiqueta DNS válido.
"""

from __future__ import annotations

import re
import unicodedata

from .errors import ValidationError

# Patrón de etiqueta DNS válida (entities.md): empieza/termina en alfanumérico,
# guiones permitidos en medio.
SUBDOMAIN_PATTERN = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")

MIN_LENGTH = 3
MAX_LENGTH = 63

# Palabras reservadas que no pueden ser un subdominio de tienda (evita colisión
# con superficies de plataforma). Conjunto conservador y ampliable en diseño.
RESERVED_WORDS = frozenset(
    {
        "www",
        "api",
        "admin",
        "platform",
        "app",
        "mail",
        "ftp",
        "static",
        "assets",
        "cdn",
        "storefront",
    }
)


def _strip_accents(value: str) -> str:
    """Elimina acentos descomponiendo a forma NFKD y quitando las marcas."""
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_slug(name: str) -> str:
    """Deriva un slug base válido a partir del nombre comercial (BR3.1).

    Normaliza a minúsculas sin acentos, reemplaza cualquier carácter no
    alfanumérico por guion, colapsa guiones repetidos y recorta a MAX_LENGTH.
    Rellena con sufijo determinista si el resultado queda por debajo del mínimo
    o es una palabra reservada, para producir siempre un candidato base válido.
    """
    if name is None or not name.strip():
        raise ValidationError(
            "El nombre es obligatorio para derivar el subdominio.",
            details=[{"field": "name", "reason": "El nombre no puede estar vacío."}],
        )

    ascii_name = _strip_accents(name).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    slug = slug[:MAX_LENGTH].strip("-")

    # Garantiza un candidato base válido aunque el nombre normalizara a algo corto,
    # vacío o reservado; la unicidad global la resuelve la reserva atómica (BR3.2).
    if len(slug) < MIN_LENGTH or slug in RESERVED_WORDS:
        slug = f"{slug}-store".strip("-") if slug else "store"
        slug = slug[:MAX_LENGTH].strip("-")
        if len(slug) < MIN_LENGTH:
            slug = "store"

    return slug


def is_valid_subdomain(candidate: str) -> bool:
    """Indica si un subdominio cumple patrón, longitud y no es palabra reservada."""
    return (
        MIN_LENGTH <= len(candidate) <= MAX_LENGTH
        and bool(SUBDOMAIN_PATTERN.match(candidate))
        and candidate not in RESERVED_WORDS
    )


def candidate_for_attempt(base_slug: str, attempt: int) -> str:
    """Genera el candidato de subdominio para un intento dado (BR3.3).

    attempt=0 devuelve el slug base; attempt=1 devuelve `slug-2`, attempt=2
    `slug-3`, etc. El sufijo se recorta para no superar MAX_LENGTH.
    """
    if attempt < 0:
        raise ValidationError("El número de intento no puede ser negativo.")
    if attempt == 0:
        return base_slug

    suffix = f"-{attempt + 1}"
    trimmed_base = base_slug[: MAX_LENGTH - len(suffix)].rstrip("-")
    return f"{trimmed_base}{suffix}"
