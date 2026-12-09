import datetime as dt
import json
import re
from importlib import resources

import pytest

from specialmeasures import RegistryError, Status, load
from specialmeasures.registry import parse

D = dt.date
REG = load()


def raw() -> dict:
    return json.loads(resources.files("specialmeasures").joinpath("data/measures.json").read_text())


def test_every_event_is_cited_and_dated_in_order() -> None:
    cite = re.compile(r"^(\d{2} FR \d+|31 CFR 1010\.\d{3})$")
    for m in REG.measures:
        dates = [e.date for e in m.events if e.date is not None]
        assert dates == sorted(dates), m.id
        for e in m.events:
            assert cite.match(e.cite), (m.id, e.cite)
            assert e.url.startswith(
                ("https://www.federalregister.gov/d/", "https://www.ecfr.gov/")
            ), e.url


def test_codified_sections_are_the_current_ecfr_subpart_f_list() -> None:
    # 31 CFR part 1010 subpart F, special-measure sections at eCFR issue date 2026-11-12.
    codified = sorted(m.cfr for m in REG.measures if m.cfr)
    assert codified == [f"31 CFR 1010.{s}" for s in (651, 653, 658, 659, 660, 661, 663, 664)]


@pytest.mark.parametrize(
    ("measure", "on", "expected"),
    [
        # Issued 2026-11-06, published 2026-11-10, effective 2026-12-10 as
        # published, extended to 2027-01-09 by 91 FR 80109.
        ("mexc-global", D(2026, 11, 5), Status.NONE),
        ("mexc-global", D(2026, 11, 6), Status.PENDING),
        ("mexc-global", D(2026, 11, 10), Status.PENDING),
        ("mexc-global", D(2026, 12, 9), Status.PENDING),
        ("mexc-global", D(2026, 12, 10), Status.PENDING),
        ("mexc-global", D(2027, 1, 8), Status.PENDING),
        ("mexc-global", D(2027, 1, 9), Status.IN_FORCE),
        # Proposed 2026-12-04 (issued 2026-12-02); a proposal starts on its FR date.
        ("united-bank-limited-uae", D(2026, 12, 3), Status.NONE),
        ("united-bank-limited-uae", D(2026, 12, 4), Status.PROPOSED),
        # Effective date was moved twice; the last one counts.
        ("cibanco", D(2025, 7, 20), Status.PENDING),
        ("cibanco", D(2025, 9, 4), Status.PENDING),
        ("cibanco", D(2025, 10, 19), Status.PENDING),
        ("cibanco", D(2025, 10, 20), Status.IN_FORCE),
        ("intercam", D(2026, 1, 1), Status.IN_FORCE),
        ("huione-group", D(2025, 6, 1), Status.PROPOSED),
        ("huione-group", D(2025, 11, 16), Status.PENDING),
        ("huione-group", D(2025, 11, 17), Status.IN_FORCE),
        ("al-huda-bank", D(2024, 7, 10), Status.PENDING),
        ("bitzlato", D(2023, 1, 31), Status.PENDING),
        ("bitzlato", D(2023, 2, 1), Status.IN_FORCE),
        # Issued 2024-09-26; the order is effective on publication, 2024-10-11.
        ("pm2btc", D(2024, 9, 25), Status.NONE),
        ("pm2btc", D(2024, 9, 26), Status.PENDING),
        ("pm2btc", D(2024, 10, 10), Status.PENDING),
        ("pm2btc", D(2024, 10, 11), Status.IN_FORCE),
        ("a7-sub-agents", D(2026, 11, 16), Status.PROPOSED),
        ("a7-sub-agents", D(2026, 10, 4), Status.NONE),
        ("cvc-mixing", D(2024, 1, 1), Status.PROPOSED),
        ("cvc-mixing", D(2026, 10, 6), Status.WITHDRAWN),
        ("ablv-bank", D(2024, 9, 26), Status.PROPOSED),
        ("ablv-bank", D(2024, 9, 27), Status.WITHDRAWN),
        ("iran", D(2019, 10, 24), Status.NONE),
        ("iran", D(2019, 11, 13), Status.PENDING),
        ("iran", D(2019, 11, 14), Status.IN_FORCE),
        ("north-korea", D(2016, 12, 8), Status.PENDING),
        ("north-korea", D(2016, 12, 9), Status.IN_FORCE),
        ("fbme-bank", D(2016, 7, 28), Status.PENDING),
        ("bank-of-dandong", D(2017, 12, 8), Status.IN_FORCE),
        # Proposals and withdrawals run from the Federal Register date, not the issue date.
        ("a7-sub-agents", D(2026, 10, 2), Status.NONE),
        ("burma", D(2000, 1, 1), Status.IN_FORCE),
    ],
)
def test_status_on(measure: str, on: dt.date, expected: Status) -> None:
    assert REG.get(measure).status_on(on) is expected


def test_issue_date_is_never_after_publication_and_never_drives_in_force() -> None:
    for m in REG.measures:
        for e in m.events:
            if e.issued is not None:
                assert e.date is not None and e.issued <= e.date, (m.id, e)
        eff = m.effective_date()
        if eff is not None:
            assert m.status_on(eff - dt.timedelta(days=1)) is not Status.IN_FORCE, m.id
            assert m.status_on(eff) is Status.IN_FORCE or m.status_on(eff) is Status.WITHDRAWN


def test_mexc_dates_match_the_order() -> None:
    m = REG.get("mexc-global")
    final = next(e for e in m.events if e.type == "final")
    assert (final.issued, final.date) == (D(2026, 11, 6), D(2026, 11, 10))
    assert final.cite == "91 FR 72420"
    assert m.effective_date() == D(2027, 1, 9)


def test_mexc_extension_is_recorded_and_the_old_date_is_gone() -> None:
    m = REG.get("mexc-global")
    ext = [e for e in m.events if e.type == "effective_extended"]
    assert [(e.date, e.cite) for e in ext] == [(D(2026, 12, 8), "91 FR 80109")]
    # Signed and announced 2026-12-04; 2026-12-08 is the Federal Register date, and
    # FinCEN's table dates it the same, so no separate issue date is recorded.
    assert ext[0].issued is None and "2026-12-04" in ext[0].note
    assert "2027-01-09" in ext[0].note
    effective = [e for e in m.events if e.type == "effective"]
    # The registry uses the DATES text. On 2026-12-08 the Federal Register API's
    # effective_on for this document said 2026-11-10; on 2026-12-09 it says 2027-01-09.
    assert [e.date for e in effective] == [D(2027, 1, 9)]
    assert "2026-11-10" in effective[0].note and "DATES" in effective[0].note
    assert m.effective_date() == D(2027, 1, 9)
    assert "2026-24887" in REG.known_documents()


def test_ubl_uae_proposal_dates_and_scope() -> None:
    m = REG.get("united-bank-limited-uae")
    (ev,) = m.events
    assert (ev.type, ev.issued, ev.date, ev.cite) == (
        "proposed",
        D(2026, 12, 2),
        D(2026, 12, 4),
        "91 FR 79594",
    )
    assert m.authority == "311" and m.measure == "correspondent_prohibition"
    assert m.match.names == () and m.match.domains == ()
    assert "expressly excluded" in m.scope


def test_issued_after_published_is_rejected() -> None:
    doc = raw()
    ev = next(m for m in doc["measures"] if m["id"] == "mexc-global")["events"][0]
    ev["issued"] = "2026-11-11"
    with pytest.raises(RegistryError, match="issued must be on or before"):
        parse(doc)


def test_known_documents_cover_every_federal_register_url() -> None:
    docs = REG.known_documents()
    assert "2026-22962" in docs and "2025-16080" in docs
    assert all(re.fullmatch(r"\d{4}-\d{5}", d) for d in docs)


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("schema",), 2, "schema"),
        (("measures", 0, "kind"), "bank", "bad kind"),
        (("measures", 0, "authority"), "312", "bad authority"),
        (("measures", 0, "events"), [], "at least one event"),
        (("measures", 0, "events", 0, "url"), "http://example.com", "https url"),
        (("measures", 0, "events", 0, "type"), "rumoured", "bad type"),
        (("measures", 0, "match", "countries"), ["mm"], "alpha-2"),
        (("measures", 1, "id"), "burma", "duplicate"),
        (("measures", 6, "events", 0, "date"), "2024-02-30", "bad date"),
    ],
)
def test_schema_errors(path: tuple, value: object, message: str) -> None:
    doc = raw()
    node = doc
    for p in path[:-1]:
        node = node[p]
    node[path[-1]] = value
    with pytest.raises(RegistryError, match=message):
        parse(doc)


def test_load_from_path(tmp_path) -> None:  # type: ignore[no-untyped-def]
    p = tmp_path / "m.json"
    p.write_text(json.dumps(raw()), encoding="utf-8")
    assert len(load(p).measures) == len(REG.measures)


def test_docs_sources_table_matches_registry() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "docs" / "sources.md").read_text("utf-8")
    rows = set()
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 7 and cells[2] != "Event" and not cells[2].startswith("---"):
            rows.add((cells[2], cells[3], cells[4], cells[5], cells[6]))
    want = {
        (
            e.type,
            e.issued.isoformat() if e.issued else "-",
            e.date.isoformat() if e.date else "-",
            e.cite,
            e.url,
        )
        for m in REG.measures
        for e in m.events
    }
    assert rows == want


def test_ubl_branch_rule_is_loaded_and_validated() -> None:
    (rule,) = REG.get("united-bank-limited-uae").match.proposed_branches
    assert rule.country == "AE" and "Pakistan" in rule.excluded and "Deira" in rule.places
    doc = raw()
    for m in doc["measures"]:
        if m["id"] == "united-bank-limited-uae":
            del m["match"]["proposed_branches"][0]["excluded"]
    with pytest.raises(RegistryError, match="proposed_branches"):
        parse(doc)
