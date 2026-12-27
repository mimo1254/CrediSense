"""Lecture d'une fiche de paie PDF par règles de texte (sans LLM, sans OCR).

Le fichier est une entrée non fiable : taille, nombre de pages et taille du contenu
décompressé sont bornés avant l'extraction.
"""
from __future__ import annotations

import io
import re
import unicodedata

from pypdf import PdfReader

from app.schemas import PayslipFields

MAX_PDF_BYTES = 2 * 1024 * 1024
MAX_PAGES = 5
MAX_PAGE_CONTENT_BYTES = 2 * 1024 * 1024
MAX_TEXT_CHARS = 50_000

_AMOUNT = r"(\d{1,3}(?:[ .]\d{3})+(?:,\d{1,3})?|\d+(?:[.,]\d{1,3})?)"


class InvalidDocument(ValueError):
    """Fichier refusé : pas un PDF lisible, ou hors limites."""


def _normalize(text: str) -> str:
    """Minuscules sans accents ; les espaces insécables deviennent des espaces."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def parse_amount(raw: str) -> float:
    value = raw.replace(" ", "")
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    elif value.count(".") > 1:
        value = value.replace(".", "")
    return float(value)


def _find_amount(text: str, label: str) -> float | None:
    # Au plus 30 caractères non numériques entre le libellé et le montant, sur la même ligne.
    match = re.search(rf"{label}[^\d\n]{{0,30}}?{_AMOUNT}", text)
    return parse_amount(match.group(1)) if match else None


def read_pdf(data: bytes) -> tuple[str, str]:
    """Retourne (texte, logiciels déclarés dans les métadonnées)."""
    if len(data) > MAX_PDF_BYTES:
        raise InvalidDocument("Fichier trop volumineux")
    if not data.startswith(b"%PDF-"):
        raise InvalidDocument("Le fichier n'est pas un PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise InvalidDocument("PDF chiffré non accepté")
        if len(reader.pages) > MAX_PAGES:
            raise InvalidDocument("Trop de pages")
        parts: list[str] = []
        for page in reader.pages:
            contents = page.get_contents()
            if contents is not None and len(contents.get_data()) > MAX_PAGE_CONTENT_BYTES:
                raise InvalidDocument("Page trop volumineuse")
            parts.append(page.extract_text())
        info = reader.metadata or {}
        tools = f"{info.get('/Producer', '')} {info.get('/Creator', '')}".strip()
    except InvalidDocument:
        raise
    except Exception as exc:  # pypdf lève des types variés sur un fichier malformé
        raise InvalidDocument("PDF illisible") from exc
    return "\n".join(parts)[:MAX_TEXT_CHARS], tools[:200]


def parse_payslip(text: str) -> PayslipFields:
    normalized = _normalize(text)
    employer = re.search(r"employeur\s*:\s*([^\n]{1,120})", normalized)
    return PayslipFields(
        employer=employer.group(1).strip() if employer else None,
        gross_salary=_find_amount(normalized, r"salaire brut"),
        net_salary=_find_amount(normalized, r"(?:net a payer|salaire net)"),
    )
