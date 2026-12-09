# Changelog

## 0.1.3 (2026-12-09)

- United Bank Limited UAE proposal: a Pakistani place in the name (Pakistan, Karachi, Lahore, Islamabad, Rawalpindi, Faisalabad, Peshawar, Multan, Quetta) now rules the match out whatever the country field says. In 0.1.2 this held for the branch-area rule but not for the scoped bare-name path, which matched any name containing `United Bank Limited` once the country was `AE`. So `United Bank Limited Lahore Branch` and `United Bank Limited Lahore UAE` with country `AE` came back as `watch`; they are now no match, as they already were with no country or `PK`. The result is no match rather than `review`: the proposal (91 FR 79594) expressly excludes Pakistan-based United Bank Limited and its branches outside the UAE, and a Pakistani city in the name points to one of those excluded branches. `review` is kept for the bare name with no country, where nothing in the record says which branch it is. Bare `United Bank Limited` with `AE`, and UAE branch-area forms, are unchanged.
- MEXC Global extension (91 FR 80109): checked against the Federal Register API on 2026-12-09, the record for 2026-24887 lists `effective_on` 2027-01-09, which agrees with the DATES text. The 0.1.1 notes said the API listed 2026-11-10. The registry date is unchanged at 2027-01-09.

## 0.1.2 (2026-12-08)

- United Bank Limited UAE proposal: the bare name `United Bank Limited` with no country is now a `review` match (new method `unscoped`), never a `hit`, because the proposal covers only the UAE branches and a bare name may be the excluded Pakistan parent. With country `AE` it is still `watch`; with `PK` or any other country nothing matches.
- Branch-area names such as `UBL Bur Dubai` and `United Bank Ltd Deira Dubai` now resolve to the UAE proposal. The rule is a bank name (`United Bank Limited` or `UBL`) followed only by the places the proposal names (the UAE, Dubai, Abu Dhabi, Sharjah, Business Bay, Deira, Bur Dubai, Gold and Diamond Park, Muroor) and words like "branch". It applies when the record has no country or `AE`, and never when the name contains a Pakistani place or the country is anything else. This replaces the four fixed aliases added in 0.1.1; `UBL`, `UBL Pakistan` and `UBL Karachi` still never match.
- New registry field `proposed_branches`, validated on load.

## 0.1.1 (2026-12-08)

- MEXC Global: FinCEN's amended order of 2026-12-04 (91 FR 80109, published 2026-12-08) moves the effective date from 2026-12-10 to 2027-01-09. The registry records the extension and the new effective date and drops the old one, so `status_on` and `screen` report `pending`, not `in_force`, from 2026-12-10 through 2027-01-08. Anyone on 0.1.0 would have started getting `hit` for MEXC on 2026-12-10.
- New entry: United Bank Limited UAE, section 311 proposal (91 FR 79594, issued 2026-12-02, published 2026-12-04, comments due 2027-01-04). The bare name only reaches the proposal when the institution country is `AE`; the Pakistan parent and non-UAE branches are excluded by the proposal itself.
- The amended MEXC Global order was signed and announced on 2026-12-04; 2026-12-08 is its Federal Register publication date. At the time the Federal Register API listed `effective_on` 2026-11-10 for it, which did not match the DATES text (2027-01-09); the registry uses the DATES text and the event note says so. On 2026-12-09 the API lists `effective_on` 2027-01-09; see 0.1.3. `watch` flags new FinCEN documents; a person adds them.
- Aliases `UBL Dubai Branch`, `UBL Dubai`, `UBL UAE` and `United Bank Limited Dubai Branch` now reach the United Bank Limited UAE proposal. `UBL`, `UBL Pakistan` and other Pakistan names do not.
- Registry `as_of` 2026-12-08; 21 actions. Tests, examples and the benchmark date moved past the new MEXC effective date.

## 0.1.0 (2026-11-16)

- Registry of 20 FinCEN special-measure actions with dated, cited events, current to the eCFR issue of 2026-11-12 and the Federal Register through 2026-11-16, including the MEXC Global order effective 2026-12-10.
- Status on a date, with effective-date extensions and withdrawals.
- Counterparty screening by name, domain and jurisdiction with five dispositions.
- `watch` command that lists FinCEN special-measure documents the registry does not cite.
- Events carry an optional `issued` date from FinCEN's special measures table next to the Federal Register publication date. A final order is `pending` from its issue date and `in_force` only from its effective date.
- Federal Register publication and effective dates for the FBME, North Korea, Bank of Dandong and Iran final rules (Iran was previously dated on its effective date).
