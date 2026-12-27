"""Remplit la base avec des dossiers FICTIFS répartis sur toutes les étapes.

Usage : python -m scripts.seed_demo --demo-ok
"""
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import DecisionRecord
from app.db.session import build_engine
from app.dossiers import service
from app.dossiers.schemas import Contact
from app.ml.model import RiskModel
from app.schemas import LoanApplication

SHARED_PHONE = "+216 20 000 000"
REASON = "Décision de démonstration, pièces vérifiées."
# nom, revenu, montant, mois, emploi, incidents, épargne, parcours, heures dans l'étape
ROWS = [
    ("Amira Ben Salah", 4200, 9000, 36, "cdi", 0, 8000, [], 3),
    ("Youssef Trabelsi", 2100, 25000, 48, "cdd", 1, 300, [], 60),
    ("Nour Gharbi", 5600, 18000, 48, "fonctionnaire", 0, 15000, [], 12),
    ("Karim Jaziri", 1800, 22000, 36, "independant", 2, 0, ["decision"], 30),
    ("Salma Kefi", 3900, 7000, 24, "cdi", 0, 6000, ["decision"], 5),
    ("Mehdi Ayari", 9500, 90000, 180, "cdi", 0, 40000, ["decision", "committee"], 90),
    ("Ines Mansour", 7800, 65000, 120, "fonctionnaire", 0, 22000, ["decision", "committee"], 10),
    ("Hatem Chaabane", 6200, 12000, 36, "cdi", 0, 20000, ["decision", "approved"], 20),
    ("Rania Bouazizi", 4800, 8000, 24, "retraite", 0, 12000,
     ["decision", "approved", "disbursed"], 70),
    ("Sami Hamdi", 1200, 40000, 36, "sans_emploi", 3, 0, ["decision", "rejected"], 40),
    ("Dorra Feki", 3100, 30000, 60, "cdd", 0, 900, [], 8),
    ("Anis Sassi", 2700, 15000, 36, "independant", 1, 500, ["decision"], 2),
]


def main() -> None:
    if "--demo-ok" not in sys.argv:
        raise SystemExit("Ajoutez --demo-ok : ce script écrit des données fictives dans la base.")
    settings = get_settings().model_copy(update={"ollama_model": None})
    model = RiskModel.load()
    with Session(build_engine(settings.database_url)) as session:
        if session.scalar(select(DecisionRecord).where(DecisionRecord.application_id == "DEMO-01")):
            raise SystemExit("Données de démonstration déjà présentes.")
        for i, row in enumerate(ROWS, start=1):
            name, income, asked, term, job, defaults, savings, path, hours = row
            application = LoanApplication(
                application_id=f"DEMO-{i:02d}", applicant_name=name, applicant_age=28 + i,
                monthly_income=income, requested_amount=asked, term_months=term,
                loan_purpose="immobilier" if asked > 50000 else "personnel",
                employment_status=job, months_employed=0 if job == "sans_emploi" else 12 * i,
                prior_defaults=defaults, savings_balance=savings,
            )
            # Trois dossiers partagent un téléphone : le réseau à découvrir.
            phone = SHARED_PHONE if i in (2, 4, 12) else f"+216 50 000 {i:03d}"
            record = service.create_dossier(
                session, application, model=model, settings=settings, actor="seed",
                role="system", contact=Contact(phone=phone),
            )
            for stage in path:
                targets = service.next_stages(record, "manager")
                # Un gros dossier passe par le comité même si le parcours dit « approuvé ».
                if stage == "approved" and "committee" in targets:
                    service.transition(session, record, "committee", REASON, "seed", "manager")
                service.transition(session, record, stage, REASON, "seed", "manager")
            record.stage_since = datetime.now(UTC) - timedelta(hours=hours)
        session.commit()
    print(f"{len(ROWS)} dossiers fictifs créés.")


if __name__ == "__main__":
    main()
