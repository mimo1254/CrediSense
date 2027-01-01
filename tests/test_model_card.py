"""Fiche du modèle, calibration et dérive."""
import numpy as np
import pytest

from app.ml import evaluation as ev
from app.ml.dataset import generate_dataset
from app.ml.train import build
from tests.test_api import client  # noqa: F401
from tests.test_dossiers import _as, _submit


def test_psi_is_zero_for_same_data_and_high_when_shifted():
    values = np.random.default_rng(0).normal(100, 10, 2000)
    ref = ev.reference(values)
    assert ev.drift_status(ev.psi(ref, values)) == "stable"
    assert ev.drift_status(ev.psi(ref, values + 30)) == "drift"


def test_threshold_table_trades_precision_for_recall():
    labels = np.array([0, 0, 0, 1, 1])
    rows = ev.threshold_table(labels, np.array([0.02, 0.2, 0.6, 0.3, 0.9]))
    assert rows[0].recall == 1.0
    assert rows[-1].recall < 1.0


def test_card_is_measured_on_unseen_data():
    X, y, names = generate_dataset(1500)
    model = build(X, y, names, "synthetic")
    card = model.card
    assert card.train_size + card.test_size < len(y)  # la validation est à part
    assert 0.5 < card.served.auc <= 1.0
    assert card.served.brier <= card.brier_baseline
    assert sum(card.reference["risk_score"].shares) == pytest.approx(1.0)


def test_model_route_is_staff_only_and_waits_for_enough_data(client):
    _submit(client)
    assert client.get("/model", headers=_as("client")).status_code == 403
    assert client.get("/model").status_code == 401
    body = client.get("/model", headers=_as("analyst")).json()
    assert body["sample_size"] == 1 and body["drift"] == []
