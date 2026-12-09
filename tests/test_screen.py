import datetime as dt

import pytest

from specialmeasures import Counterparty, Disposition, Method, load, screen

D = dt.date
REG = load()
AFTER = D(2027, 1, 15)


def top(name: str = "", country: str = "", domain: str = "", on: dt.date = AFTER):  # type: ignore[no-untyped-def]
    hits = screen(REG, Counterparty(name, country, domain), on)
    return hits[0] if hits else None


@pytest.mark.parametrize(
    ("name", "measure"),
    [
        ("MEXC GLOBAL LTD", "mexc-global"),
        ("MX Global Limited", "mexc-global"),
        ("GIDA TECHNOLOGY AG", "mexc-global"),
        ("Haowang Guarantee", "huione-group"),
        ("HUIONE PAY PLC", "huione-group"),
        ("Huione Crypto Sp. z o.o.", "huione-group"),
        ("BANK OF DANDONG CO LTD", "bank-of-dandong"),
        ("FBME BANK LTD", "fbme-bank"),
        ("Syrian Lebanese Commercial Bank", "commercial-bank-of-syria"),
        ("CIBANCO SA INSTITUCION DE BANCA MULTIPLE", "cibanco"),
        ("VECTOR CASA DE BOLSA SA DE CV", "vector-casa-de-bolsa"),
        ("Bitzlato Ltd", "bitzlato"),
        ("ChangeBot", "bitzlato"),
        ("Al Huda Bank", "al-huda-bank"),
    ],
)
def test_strong_name_hits(name: str, measure: str) -> None:
    h = top(name)
    assert h is not None and h.measure_id == measure
    assert h.disposition is Disposition.HIT
    assert h.method in (Method.EXACT, Method.TOKENS)


def test_mexc_is_pending_before_january_9() -> None:
    for on in (D(2026, 11, 16), D(2026, 12, 10), D(2027, 1, 8)):
        h = top("MEXC Global", on=on)
        assert h is not None and h.disposition is Disposition.PENDING, on
    h = top("MEXC Global", on=D(2027, 1, 9))
    assert h is not None and h.disposition is Disposition.HIT


def test_mexc_us_office_is_review_not_hit() -> None:
    h = top("MEXC Global", country="US")
    assert h is not None and h.disposition is Disposition.REVIEW


def test_name_inside_a_longer_field() -> None:
    h = top("ORDERING INST: INTERCAM BANCO S.A. MEXICO CITY")
    assert h is not None and h.measure_id == "intercam" and h.method is Method.TOKENS


def test_typo_is_review() -> None:
    h = top("Bitzlatto Limited")
    assert h is not None and h.measure_id == "bitzlato"
    assert h.method is Method.FUZZY and h.disposition is Disposition.REVIEW


# Names from footnote 1 of the MEXC order, 91 FR 72420.
MEXC_ORDER_NAMES = (
    "MEXC Global Ltd",
    "MX Global Ltd",
    "MEXC Estonia OÜ",
    "GIDA Technology AG",
    "MXC Global Ltd",
    "MEXC Global Foundation Ltd",
    "MEXC Singapore Pte Ltd",
)
PM2BTC_DOMAINS = (
    "pm2btc.me",
    "btc2pm.me",
    "pm2cashin.me",
    "btc2cashin.me",
    "pm2wm.me",
    "btc2wm.me",
)


@pytest.mark.parametrize("name", MEXC_ORDER_NAMES)
def test_every_name_in_the_mexc_order_hits_mexc(name: str) -> None:
    assert name in REG.get("mexc-global").match.names
    h = top(name)
    assert h is not None and h.measure_id == "mexc-global" and h.method is Method.EXACT


@pytest.mark.parametrize("domain", PM2BTC_DOMAINS)
def test_pm2btc_domains_belong_to_pm2btc_only(domain: str) -> None:
    # Regression: an earlier summary listed these as MEXC aliases. They come from
    # the PM2BTC order (89 FR 82499) and nothing else.
    owners = [m.id for m in REG.measures if domain in m.match.domains]
    assert owners == ["pm2btc"]
    hits = screen(REG, Counterparty("", "", f"https://{domain}/"), AFTER)
    assert {h.measure_id for h in hits} == {"pm2btc"}
    assert not any(domain.split(".")[0] in n.lower() for n in REG.get("mexc-global").match.names)


def test_mexc_domain_list_is_only_mexc_com() -> None:
    assert REG.get("mexc-global").match.domains == ("mexc.com",)


def test_domains() -> None:
    h = top(domain="https://btc2cashin.me/rates")
    assert h is not None and h.measure_id == "pm2btc" and h.method is Method.DOMAIN
    h = top(domain="www.mexc.com")
    assert h is not None and h.measure_id == "mexc-global"


@pytest.mark.parametrize(
    ("country", "measure"), [("IR", "iran"), ("kp", "north-korea"), ("MM", "burma")]
)
def test_jurisdictions(country: str, measure: str) -> None:
    h = top("Some Bank", country=country)
    assert h is not None and h.measure_id == measure and h.method is Method.COUNTRY


def test_proposed_names_only_watch() -> None:
    h = top("Galadriel Trading FZCO")
    assert h is not None and h.measure_id == "a7-sub-agents" and h.disposition is Disposition.WATCH
    h = top("H-Pay Service PLC")
    assert h is not None and h.measure_id == "huione-group" and h.disposition is Disposition.WATCH


def test_banque_misr_needs_uae() -> None:
    assert top("Banque Misr", country="EG") is None
    h = top("Banque Misr", country="AE")
    assert (
        h is not None and h.measure_id == "banque-misr-uae" and h.disposition is Disposition.WATCH
    )
    h = top("Banque Misr UAE")
    assert h is not None and h.disposition is Disposition.WATCH


def test_ubl_needs_uae() -> None:
    assert top("United Bank Limited", country="PK") is None
    assert top("United Bank Ltd", country="GB") is None
    h = top("UNITED BANK LIMITED", country="AE")
    assert (
        h is not None
        and h.measure_id == "united-bank-limited-uae"
        and h.disposition is Disposition.WATCH
    )
    h = top("United Bank Limited UAE")
    assert h is not None and h.disposition is Disposition.WATCH
    # Different UAE banks with overlapping words.
    for name in ("United Arab Bank PJSC", "Commercial Bank of Dubai", "Bank of Baroda"):
        hit = top(name, country="AE")
        assert hit is None or hit.measure_id != "united-bank-limited-uae", name


def test_ubl_dubai_branch_aliases_reach_the_uae_proposal() -> None:
    for name in ("UBL Dubai Branch", "UBL Dubai", "UBL UAE", "United Bank Limited Dubai Branch"):
        for country in ("", "AE"):
            h = top(name, country=country)
            assert h is not None, (name, country)
            assert h.measure_id == "united-bank-limited-uae", (name, country)
            assert h.disposition is Disposition.WATCH, (name, country)
    h = top("ubl dubai branch")
    assert h is not None and h.measure_id == "united-bank-limited-uae"


def test_ubl_pakistan_never_matches_the_uae_proposal() -> None:
    for name in (
        "UBL",
        "UBL Pakistan",
        "UBL Karachi",
        "UBL Lahore Branch",
        "United Bank Limited Pakistan",
        "United Bank Limited Karachi",
        "UBL Head Office",
    ):
        for country in ("", "PK", "GB"):
            hit = top(name, country=country)
            assert hit is None or hit.measure_id != "united-bank-limited-uae", (name, country)


def test_bare_ubl_name_without_country_is_review_not_a_hit() -> None:
    # The order covers the UAE branches only; a bare name could be the excluded Pakistan parent.
    for name in ("United Bank Limited", "UNITED BANK LTD", "United Bank Limited."):
        h = top(name)
        assert h is not None, name
        assert h.measure_id == "united-bank-limited-uae", name
        assert h.disposition is Disposition.REVIEW and h.disposition is not Disposition.HIT, name
        assert h.method is Method.UNSCOPED, name
    # With a country it is decided: AE is the covered branch, anything else is not.
    h = top("United Bank Limited", country="AE")
    assert h is not None and h.disposition is Disposition.WATCH and h.method is Method.EXACT
    for country in ("PK", "pk", "GB", "US"):
        assert top("United Bank Limited", country=country) is None, country
    # Only the exact bare name is a review; longer names that say Pakistan are not.
    for name in ("United Bank Limited Pakistan", "United Bank Limited Karachi", "UBL"):
        assert top(name) is None, name


def test_ubl_branch_area_forms_resolve_to_the_uae_branch() -> None:
    names = (
        "UBL Bur Dubai",
        "United Bank Ltd Deira Dubai",
        "United Bank Limited Business Bay Dubai",
        "UBL Muroor Branch",
        "UBL Gold and Diamond Park Dubai",
        "UBL Abu Dhabi",
        "UBL Sharjah Branch",
        "Branch of UBL in Sharjah",
        "united bank limited, deira, dubai, uae",
    )
    for name in names:
        for country in ("", "AE"):
            h = top(name, country=country)
            assert h is not None, (name, country)
            assert h.measure_id == "united-bank-limited-uae", (name, country)
            assert h.disposition is Disposition.WATCH, (name, country)


def test_ubl_branch_area_forms_never_match_when_the_record_says_pakistan() -> None:
    names = (
        "UBL Bur Dubai",
        "United Bank Ltd Deira Dubai",
        "UBL Dubai Branch",
        "United Bank Limited UAE",
        "UBL Abu Dhabi",
        "United Bank Limited",
        "UBL",
    )
    for name in names:
        for country in ("PK", "pk"):
            assert top(name, country=country) is None, (name, country)
    # A Pakistan place in the name rules the match out whatever the country field says.
    for name in (
        "UBL Karachi Dubai",
        "UBL Pakistan Dubai Branch",
        "United Bank Limited Lahore UAE",
    ):
        assert top(name) is None, name
    # Other banks with Dubai branches are not UBL.
    for name in (
        "United Bank of Africa Dubai",
        "United Arab Bank Deira Dubai",
        "Bank of Baroda Bur Dubai",
    ):
        hit = top(name)
        assert hit is None or hit.measure_id != "united-bank-limited-uae", name


@pytest.mark.parametrize(
    "name",
    [
        "United Bank Limited Lahore Branch",
        "United Bank Limited Lahore UAE",
        "United Bank Limited Lahore",
        "United Bank Ltd Lahore",
        "Lahore United Bank Limited",
        "United Bank Limited Karachi",
        "United Bank Limited Karachi UAE",
        "United Bank Limited Islamabad Branch",
        "United Bank Limited Rawalpindi",
        "United Bank Limited Faisalabad",
        "United Bank Limited Peshawar Branch",
        "United Bank Limited Multan",
        "United Bank Limited Quetta",
        "United Bank Limited Pakistan",
    ],
)
@pytest.mark.parametrize("country", ["", "AE", "ae", "PK", "pk"])
def test_pakistani_place_in_the_name_rules_out_the_uae_proposal(name: str, country: str) -> None:
    # 91 FR 79594 expressly excludes Pakistan-based United Bank Limited and its branches
    # outside the UAE. In 0.1.2 the scoped bare-name path ignored the excluded list when the
    # country was AE, so "United Bank Limited Lahore Branch" came back as watch.
    hits = screen(REG, Counterparty(name, country), AFTER)
    assert all(h.measure_id != "united-bank-limited-uae" for h in hits), (name, country)


def test_uae_branch_forms_still_match_with_country_ae() -> None:
    for name in ("United Bank Limited", "United Bank Limited UAE", "UBL Dubai Branch"):
        h = top(name, country="AE")
        assert h is not None, name
        assert h.measure_id == "united-bank-limited-uae", name
        assert h.disposition is Disposition.WATCH, name


def test_withdrawn_is_info() -> None:
    h = top("ABLV Bank AS")
    assert h is not None and h.disposition is Disposition.INFO


@pytest.mark.parametrize(
    "name",
    [
        "Mexico City Credit Union",
        "MX Logistics",
        "Global Bank of Commerce",
        "Commercial Bank of Dubai",
        "Vector Capital LLC",
        "Pearl Harbor Savings",
        "Midas Touch Auto Repair",
        "Bank of America",
        "Intercontinental Exchange",
    ],
)
def test_ordinary_names_do_not_hit(name: str) -> None:
    hits = [h for h in screen(REG, Counterparty(name), AFTER) if h.disposition is Disposition.HIT]
    assert hits == []


def test_one_hit_per_measure_and_ordering() -> None:
    hits = screen(REG, Counterparty("MEXC Global Ltd", domain="mexc.com"), AFTER)
    assert [h.measure_id for h in hits].count("mexc-global") == 1
    assert hits[0].method is Method.EXACT


def test_before_anything_published_no_hit() -> None:
    assert top("MEXC Global", on=D(2026, 1, 1)) is None
