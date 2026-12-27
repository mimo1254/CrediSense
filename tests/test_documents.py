"""Tests de la fraude documentaire avec de faux PDF construits en mémoire."""
import pytest

from app.documents.extract import InvalidDocument, parse_amount, parse_payslip, read_pdf
from tests.test_api import _auth, _payload, client  # noqa: F401  (fixture réutilisée)

URL = "/applications/API-1/documents"


def make_pdf(lines, producer="Logiciel de paie", pages=1) -> bytes:
    text = " T* ".join(f"({line}) Tj" for line in lines)
    stream = f"BT /F1 12 Tf 14 TL 50 750 Td {text} ET".encode("cp1252")
    kids = " ".join(["3 0 R"] * pages)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode(),
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        f"<< /Producer ({producer}) >>".encode("cp1252"),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info 6 0 R >>\n" % (len(objects) + 1)
    out += b"startxref\n%d\n%%%%EOF" % xref
    return bytes(out)


def payslip(net="4 900,00", gross="6 000,00", **options) -> bytes:
    return make_pdf(
        ["Employeur : ACME", f"Salaire brut : {gross}", f"Net à payer : {net}"], **options
    )


def _send(client, data, url=URL):
    files = {"file": ("fiche.pdf", data, "application/pdf")}
    return client.post(url, files=files, headers=_auth())


def _analyze(client, application_id="API-1"):
    res = client.post(
        "/applications/analyze",
        json=_payload(application_id=application_id),
        headers=_auth(),
    )
    assert res.json()["decision"]["decision"] == "approved"


@pytest.mark.parametrize(
    "raw, value",
    [("2 800,00", 2800.0), ("2.800,50", 2800.5), ("2800.00", 2800.0), ("1.234.567", 1234567.0)],
)
def test_parse_amount(raw, value):
    assert parse_amount(raw) == value


def test_extract_fields_from_pdf():
    text, tools = read_pdf(payslip())
    fields = parse_payslip(text)
    assert (fields.employer, fields.gross_salary, fields.net_salary) == ("acme", 6000.0, 4900.0)
    assert "Logiciel de paie" in tools


@pytest.mark.parametrize(
    "data",
    [b"MZ pas un pdf", b"%PDF-1.4 tronque", payslip(pages=6), b"%PDF-" + b"0" * (2 * 1024 * 1024)],
    ids=["pas-pdf", "corrompu", "trop-de-pages", "trop-gros"],
)
def test_invalid_files_are_refused(data):
    with pytest.raises(InvalidDocument):
        read_pdf(data)


def test_coherent_payslip_keeps_approval(client):  # noqa: F811
    _analyze(client)
    res = _send(client, payslip())
    assert res.status_code == 201
    assert res.json()["signals"] == []
    assert res.json()["decision"] == "approved"


def test_income_mismatch_sends_to_manual_review(client):  # noqa: F811
    _analyze(client)
    res = _send(client, payslip(net="2 800,00"))
    assert res.json()["decision"] == "manual_review"
    assert [s["id"] for s in res.json()["signals"]] == ["DOC_INCOME_MISMATCH"]

    stored = client.get("/applications/API-1", headers=_auth()).json()["decision"]
    assert stored["decision"] == "manual_review"
    assert "2800" in stored["rule_hits"][-1]["evidence"]
    assert stored["report"].startswith("Décision après contrôle du document : examen manuel")
    assert client.get("/applications", headers=_auth()).json()[0]["decision"] == "manual_review"


def test_net_over_gross(client):  # noqa: F811
    _analyze(client)
    res = _send(client, payslip(net="7 000,00", gross="6 000,00"))
    assert "DOC_NET_OVER_GROSS" in [s["id"] for s in res.json()["signals"]]


@pytest.mark.parametrize(
    "data, signal",
    [
        (payslip(producer="Adobe Photoshop"), "DOC_EDITING_TOOL"),
        (make_pdf(["Document sans montant"]), "DOC_UNREADABLE"),
    ],
)
def test_weak_signals_do_not_change_decision(client, data, signal):  # noqa: F811
    _analyze(client)
    res = _send(client, data)
    assert [s["id"] for s in res.json()["signals"]] == [signal]
    assert res.json()["decision"] == "approved"


def test_same_file_twice_and_on_another_application(client):  # noqa: F811
    _analyze(client)
    _analyze(client, "API-2")
    data = payslip()
    assert _send(client, data).status_code == 201
    assert _send(client, data).status_code == 409
    reused = _send(client, data, "/applications/API-2/documents")
    assert reused.json()["decision"] == "manual_review"
    assert [s["id"] for s in reused.json()["signals"]] == ["DOC_REUSED"]


def test_api_refuses_bad_requests(client):  # noqa: F811
    assert _send(client, payslip(), "/applications/NOPE/documents").status_code == 404
    _analyze(client)
    assert _send(client, b"pas un pdf").status_code == 422
    assert _send(client, b"0" * (3 * 1024 * 1024)).status_code == 413
    files = {"file": ("fiche.pdf", payslip(), "application/pdf")}
    assert client.post(URL, files=files).status_code == 401


def test_upload_larger_than_json_limit_is_accepted(client):  # noqa: F811
    _analyze(client)
    data = payslip() + b"\n%" + b"a" * 200_000
    assert _send(client, data).status_code == 201


def test_list_checks(client):  # noqa: F811
    _analyze(client)
    assert client.get(URL, headers=_auth()).json() == []
    _send(client, payslip(net="2 800,00"))
    (check,) = client.get(URL, headers=_auth()).json()
    assert (check["declared_income"], check["fields"]["net_salary"]) == (5000, 2800)
    assert client.get("/applications/NOPE/documents", headers=_auth()).status_code == 404
    assert client.get(URL).status_code == 401
