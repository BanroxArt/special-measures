"""Screen a counterparty against the registry.

A hit says which measure a counterparty resembles, how the match was made,
and where that measure stood on the transaction date. It never says a
payment is prohibited: that depends on the institution type, the account,
the scope text of the measure and the facts, which a person has to read.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum

from .normalize import host_matches, key, similarity, tokens
from .registry import BranchRule, Measure, Registry, Status

FUZZY_THRESHOLD = 0.62
# Below this many characters a fuzzy score is noise ("MX" vs "MEXC").
MIN_FUZZY_LEN = 6


class Method(StrEnum):
    EXACT = "exact"  # normalised name equals an alias
    TOKENS = "tokens"  # every alias token appears in the name, in order
    DOMAIN = "domain"  # host is a listed domain or a subdomain of one
    COUNTRY = "country"  # institution country is a listed jurisdiction
    FUZZY = "fuzzy"  # trigram similarity above the threshold
    UNSCOPED = "unscoped"  # exact name of a country-scoped proposal, but no country was given


class Disposition(StrEnum):
    HIT = "hit"  # in force, strong match: escalate before the payment moves
    REVIEW = "review"  # in force, weak match: a person compares the details
    PENDING = "pending"  # final but not yet effective on the payment date
    WATCH = "watch"  # proposed only, or a name only a proposal would add
    INFO = "info"  # withdrawn


# Words that may sit between a bank's name and its branch's place: "UBL Dubai Branch".
_BRANCH_FILLER = frozenset({"branch", "br", "office", "main", "of", "in", "at"})

_STRONG = frozenset({Method.EXACT, Method.TOKENS, Method.DOMAIN, Method.COUNTRY})


@dataclass(frozen=True, slots=True)
class Counterparty:
    name: str = ""
    country: str = ""  # ISO 3166-1 alpha-2 of the institution, if known
    domain: str = ""  # host or URL, for CVC exchangers


@dataclass(frozen=True, slots=True)
class Hit:
    measure_id: str
    target: str
    authority: str
    cite: str
    matched: str
    method: Method
    score: float
    status: Status
    disposition: Disposition
    scope: str

    def as_dict(self) -> dict[str, object]:
        return {
            "measure": self.measure_id,
            "target": self.target,
            "authority": self.authority,
            "cite": self.cite,
            "matched": self.matched,
            "method": str(self.method),
            "score": round(self.score, 3),
            "status": str(self.status),
            "disposition": str(self.disposition),
            "scope": self.scope,
        }


def _contains_in_order(hay: tuple[str, ...], needle: tuple[str, ...]) -> bool:
    if not needle or len(needle) > len(hay):
        return False
    n = len(needle)
    return any(hay[i : i + n] == needle for i in range(len(hay) - n + 1))


def _name_method(query: str, alias: str) -> tuple[Method, float] | None:
    qk, ak = key(query), key(alias)
    if not qk or not ak:
        return None
    if qk == ak:
        return Method.EXACT, 1.0
    if _contains_in_order(tokens(query), tokens(alias)):
        return Method.TOKENS, 1.0
    q_toks, a_toks = set(tokens(query)), set(tokens(alias))
    if q_toks < a_toks:
        # The query is the alias minus a qualifier ("Banque Misr" vs "Banque Misr UAE").
        # The qualifier is what scopes the measure, so this is not evidence of a match.
        return None
    if min(len(qk), len(ak)) >= MIN_FUZZY_LEN:
        s = similarity(query, alias)
        if s >= FUZZY_THRESHOLD:
            return Method.FUZZY, s
    return None


def _branch_match(query: str, rule: BranchRule, country: str) -> bool:
    """Bank name plus only place names and filler, in a record not from another country."""
    if country and country.upper() != rule.country:
        return False
    toks = tokens(query)
    if any(_contains_in_order(toks, tokens(x)) for x in rule.excluded):
        return False
    places = sorted((tokens(p) for p in rule.places), key=len, reverse=True)
    for bank in rule.banks:
        b = tokens(bank)
        for i in range(len(toks) - len(b) + 1):
            if toks[i : i + len(b)] != b:
                continue
            rest = toks[:i] + toks[i + len(b) :]
            seen_place = False
            j = 0
            while j < len(rest):
                hit = next((p for p in places if rest[j : j + len(p)] == p), None)
                if hit is not None:
                    seen_place = True
                    j += len(hit)
                elif rest[j] in _BRANCH_FILLER:
                    j += 1
                else:
                    break
            else:
                if seen_place:
                    return True
    return False


def _disposition(status: Status, method: Method, alias_kind: str) -> Disposition | None:
    if alias_kind == "withdrawn" or status is Status.WITHDRAWN:
        return Disposition.INFO
    if alias_kind == "proposed_unscoped":
        return Disposition.REVIEW
    if alias_kind == "proposed" or status is Status.PROPOSED:
        return Disposition.WATCH
    if status is Status.PENDING:
        return Disposition.PENDING
    if status is Status.IN_FORCE:
        return Disposition.HIT if method in _STRONG else Disposition.REVIEW
    return None


def _names_excluded_place(query: str, m: Measure, country: str) -> bool:
    """True when the name contains a place that a branch rule for ``country`` excludes.

    The scoped bare-name path ("United Bank Limited" with country AE) matches any name that
    contains the bank name, so without this check "United Bank Limited Lahore Branch" with
    country AE reached the UAE proposal although Lahore is on the excluded list.
    """
    toks = tokens(query)
    for rule in m.match.proposed_branches:
        if rule.country != country.upper():
            continue
        if any(_contains_in_order(toks, tokens(x)) for x in rule.excluded):
            return True
    return False


def _best(
    m: Measure, cp: Counterparty
) -> list[tuple[str, Method, float, str]]:  # (matched, method, score, alias_kind)
    found: list[tuple[str, Method, float, str]] = []
    if cp.name:
        for kind, aliases in (
            ("current", m.match.names),
            ("proposed", m.match.proposed_names),
            ("withdrawn", m.match.withdrawn_names),
        ):
            for alias in aliases:
                r = _name_method(cp.name, alias)
                if r:
                    found.append((alias, r[0], r[1], kind))
        for scoped in m.match.proposed_scoped:
            r = _name_method(cp.name, scoped.name)
            if (
                r
                and cp.country.upper() == scoped.country
                and not _names_excluded_place(cp.name, m, scoped.country)
            ):
                found.append((f"{scoped.name} [{scoped.country}]", r[0], r[1], "proposed"))
            elif r and not cp.country and r[0] is Method.EXACT:
                # The bare name of a proposal that covers one country's branches. Without a
                # country it may be the covered branch or the excluded parent: a person decides.
                found.append(
                    (f"{scoped.name} [country unknown]", Method.UNSCOPED, 1.0, "proposed_unscoped")
                )
        for rule in m.match.proposed_branches:
            if _branch_match(cp.name, rule, cp.country):
                found.append(
                    (f"{rule.banks[0]} [{rule.country} branch]", Method.TOKENS, 1.0, "proposed")
                )
    if cp.domain:
        for d in m.match.domains:
            if host_matches(cp.domain, d):
                found.append((d, Method.DOMAIN, 1.0, "current"))
    if cp.country and cp.country.upper() in m.match.countries:
        found.append((cp.country.upper(), Method.COUNTRY, 1.0, "current"))
    return found


_RANK = {
    Method.EXACT: 0,
    Method.DOMAIN: 1,
    Method.COUNTRY: 2,
    Method.TOKENS: 3,
    Method.FUZZY: 4,
    Method.UNSCOPED: 5,
}


def screen(registry: Registry, cp: Counterparty, on: dt.date) -> list[Hit]:
    """All measures the counterparty resembles, strongest first, one hit per measure."""
    hits: list[Hit] = []
    for m in registry.measures:
        candidates = _best(m, cp)
        if not candidates:
            continue
        candidates.sort(key=lambda c: (_RANK[c[1]], -c[2], c[3] != "current"))
        matched, method, score, alias_kind = candidates[0]
        status = m.status_on(on)
        disp = _disposition(status, method, alias_kind)
        if disp is None:
            continue
        if disp is Disposition.HIT and cp.country.upper() in m.match.excluded_countries:
            # e.g. MEXC Global's U.S. offices are outside the order.
            disp = Disposition.REVIEW
        hits.append(
            Hit(
                m.id,
                m.target,
                m.authority,
                m.primary_cite(),
                matched,
                method,
                score,
                status,
                disp,
                m.scope,
            )
        )
    order = list(Disposition)
    hits.sort(key=lambda h: (order.index(h.disposition), _RANK[h.method], -h.score))
    return hits
