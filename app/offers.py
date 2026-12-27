"""Offre de prêt en PDF, scellée (HMAC) et vérifiable par un QR code.

Document de démonstration : ce n'est ni un contrat ni une signature électronique.
"""
from __future__ import annotations

import hashlib
import hmac
from io import BytesIO

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.config import Settings
from app.db.models import DecisionRecord

OFFERED = ("approved", "disbursed")


def seal_key(settings: Settings) -> bytes | None:
    """Sans clé privée, aucun sceau : un sceau devinable ne prouverait rien."""
    key = settings.identifier_secret or settings.supabase_jwt_secret
    return key.encode() if key else None


def approval_date(record: DecisionRecord) -> str:
    moment = record.approved_at or record.stage_since or record.created_at
    return moment.strftime("%Y-%m-%d")


def seal(record: DecisionRecord, key: bytes) -> str:
    data = "|".join(
        [
            record.application_id,
            f"{record.application['requested_amount']:.2f}",
            str(record.application["term_months"]),
            approval_date(record),
        ]
    )
    return hmac.new(key, f"offer:{data}".encode(), hashlib.sha256).hexdigest()


def offer_pdf(record: DecisionRecord, key: bytes, public_url: str) -> bytes:
    stamp = seal(record, key)
    link = f"{public_url.rstrip('/')}/verify/{record.application_id}?seal={stamp}"
    amount = record.application["requested_amount"]
    months = record.application["term_months"]
    out = BytesIO()
    page = canvas.Canvas(out, pagesize=A4)
    width, height = A4
    page.setTitle(f"Offre {record.application_id}")
    page.setFont("Helvetica-Bold", 22)
    page.drawString(60, height - 80, "CrediSense : accord de prêt")
    page.setFont("Helvetica", 10)
    page.drawString(60, height - 100, "Projet de démonstration. Document sans valeur contractuelle.")
    page.setFont("Helvetica", 12)
    rows = [
        ("Dossier", record.application_id),
        ("Demandeur", record.application["applicant_name"][:60]),
        ("Montant", f"{amount:,.2f} DT".replace(",", " ")),
        ("Durée", f"{months} mois"),
        ("Mensualité hors intérêts", f"{amount / months:,.2f} DT".replace(",", " ")),
        ("Approuvé le", approval_date(record)),
    ]
    for i, (label, value) in enumerate(rows):
        y = height - 160 - i * 26
        page.drawString(60, y, label)
        page.drawString(260, y, value)
    qr = QrCodeWidget(link)
    left, bottom, right, top = qr.getBounds()
    size = 130
    drawing = Drawing(size, size, transform=[size / (right - left), 0, 0, size / (top - bottom), 0, 0])
    drawing.add(qr)
    renderPDF.draw(drawing, page, 60, 180)
    page.setFont("Helvetica", 9)
    page.drawString(60, 165, "Scannez pour vérifier que ce document n'a pas été modifié.")
    page.drawString(60, 150, f"Sceau : {stamp}")
    page.save()
    return out.getvalue()
