# Proposal: preference-erosion scenarios for the tariff layer

> **Owner's decision (2026-12-24): Partly decided; work is for the next round.** See "Owner's decisions (2026-12-24)" at the end.

Status: **proposal for the owner's decision. Nothing here is implemented, and no code or
config has been changed.** Drafted 2026-12-12. The tariff layer stays `pilot_unreconciled`
(`BUILD_STATUS.md`) until the reconciliation gate passes. Nothing below goes into
`data/public` before that.

This proposal builds on `proposals/tariff_next_round.md`: its HS correspondence step, its
EU MFN check and its proposed `LEGAL_ENTITLEMENT` value class. It does not replace them.

## The lesson built in

Bangladesh's advantage in a market can shrink from two sides at once. It loses its own
preferences when LDC graduation takes effect. Meanwhile its competitors can gain
preferences through their own agreements, sometimes in the same years. And a small
preference margin may be worth nothing in practice if proving origin costs more than the
duty saved.

So every result below keeps the two sides apart:

- the **Bangladesh side**: what Bangladesh loses when its own preferences end;
- the **competitor side**: what competitors gain, or lose, through their own agreements
  and schemes.

The method is the same for every destination. Nothing is tailored to one country.

## What changed: graduation did not take effect on 24 November 2026

**Bangladesh is still an LDC on 12 December 2026. Graduation is now scheduled for
24 November 2029.**

- The draft resolution A/81/L.8 (dated 20 October 2026), "Extension of the preparatory
  period preceding the graduation of Bangladesh and Nepal from the least developed country
  category", says in operative paragraph 3 that the General Assembly "Decides, on an
  exceptional basis, to extend by an additional period of three years, until 24 November
  2029, the preparatory period for Bangladesh". Read on docs.un.org
  (https://docs.un.org/en/A/81/L.8) on 2026-12-12.
- UN press release GA/12802 (29 October 2026, 29th and 30th meetings) records that the
  Assembly adopted A/81/L.8. Read on press.un.org
  (https://press.un.org/en/2026/ga12802.doc.htm) on 2026-12-12.
- The number of the adopted resolution, reported as A/RES/81/8, is **not verified**. I saw
  it only in a search snippet. Cite it as "draft A/81/L.8, adopted 29 October 2026" until
  the adopted text has been read.

Consequences:

- `config/tariffs.yml` still says the scheduled date of 24 November 2026 stands, and that
  the extension has not been acted on. Both statements are now out of date. Updating the
  config is a decision for the owner and is **not** done here.
- Every market's statement about "the end of 2029" and similar dates was written before
  the extension. All of them need re-reading against the new date.
- Scenario (a), "today", is dated **2026-12-12**, with Bangladesh treated as an LDC in
  every market.

## How the facts were checked

Six research passes on 2026-12-12 read official sources where they could be opened. The
full notes, with every URL, quote and date read, are in the shared notes folder for this
group of sessions (`research_1` to `research_6`), not in the repository.

Every register row carries one of these verification levels:

| Level | Meaning |
|---|---|
| `verified_official` | Read on an official site (UN, EUR-Lex, a ministry, a customs authority, a gazette). |
| `verified_copy` | Read in a faithful copy of the official text: the Council's adopted text, or an EUR-Lex mirror. **Re-read on the official site before citing.** |
| `secondary` | Reported only by a news agency, including Bangladesh's state agency BSS. |
| `inference` | Follows from verified texts but is stated by no source. |
| `unverified` | Could not be opened or confirmed. |

Many official sites refused automated reading: EUR-Lex, legislation.gov.uk, Justice Laws
(Canada), DFAT and ABF (Australia), MOFA and METI (Japan), and commerce.gov.in and CBIC
(India). So several rows are `unverified` or `verified_copy`. **No row may be used in a
computation until it is `verified_official`.** The other levels are placeholders that say
what to read.

---

## 1. Coverage: destinations taking about 90% of Bangladesh's exports

### Shares

These come from the current build, `data/derived/annual/year=*/bd_destination.parquet`
(BACI 202601, HS2012). The EU is treated as EU27 in every year, so its composition stays
fixed and the UK is always separate. Script: `shares.py` in the shared notes folder (run
2026-12-12, not part of the build).

| # | Territory | 2024 USD bn | 2024 share % | 2024 cumulative % | 2022-24 average share % |
|---|---|---|---|---|---|
| 1 | European Union (EU27) | 30.823 | 52.42 | 52.42 | 50.81 |
| 2 | United States | 8.685 | 14.77 | 67.18 | 15.91 |
| 3 | United Kingdom | 4.171 | 7.09 | 74.28 | 7.29 |
| 4 | India | 1.862 | 3.17 | 77.44 | 3.16 |
| 5 | Canada | 1.568 | 2.67 | 80.11 | 2.88 |
| 6 | Japan | 1.519 | 2.58 | 82.69 | 2.62 |
| 7 | China | 1.161 | 1.97 | 84.67 | 1.73 |
| 8 | Switzerland | 1.072 | 1.82 | 86.49 | 1.81 |
| 9 | Australia | 1.041 | 1.77 | 88.26 | 1.68 |
| 10 | Türkiye | 0.876 | 1.49 | 89.75 | 1.21 |
| 11 | Mexico | 0.685 | 1.16 | 90.91 | 1.05 |
| 12 | Republic of Korea | 0.683 | 1.16 | 92.08 | 1.10 |

Total Bangladesh exports in 2024: USD 58.805 bn. Within the EU, Germany takes 27.8%,
France 13.9%, Poland 12.9% and Spain 12.3%.

**Proposed coverage: all twelve.** Eleven territories reach 90.91% in 2024. Korea is
added for two reasons: it is level with Mexico in 2024 (USD 0.683 bn against 0.685 bn),
and it ranks above Mexico on the 2022-24 average. Twelve territories cover 92.08% in 2024.

**Two cautions about the 2024 BACI year:**

- **2024 has fewer destinations.** The build records Bangladesh exports to 128
  destinations in 2024, against 156 in 2022 and 155 in 2023.
- **The United Arab Emirates is missing from 2024.** Bangladesh exported USD 0.808 bn
  there in 2022 and 0.820 bn in 2023 (about 1.4% each year), but 2024 has no UAE row.
  On the 2022-24 average the UAE ranks 13th (0.89%), with Saudi Arabia 14th (0.80%).
  This looks like a reporting gap in the latest BACI year, not a real collapse. I propose
  to note it, and not to add the UAE unless the owner wants coverage based on the
  average.

### Official sources and mapping to HS6 2012

**How every national line maps to HS6 2012.** The same two steps apply in every market:

1. **National line → HS6 of the nomenclature in force that year.** Every national tariff
   line nests inside one HS6 subheading of the HS edition the country applied that year.
   Its first six digits *are* that subheading. Rates are averaged over the national lines
   under the HS6 (simple average), and three things are kept with the average: the number
   of lines, the minimum and maximum, and the number of lines with a non-ad-valorem duty.
   Lines with a compound or specific duty are refused, as `duty.py` does now. An HS6 where
   some lines are refused carries a status saying so. The average is never computed over
   the remaining lines and presented as complete.
2. **HS6 of year t's edition → HS6 2012, one-to-one only.** Use the UN Statistics
   Division correspondence tables (HS2017→HS2012, HS2022→HS2012). A code is mapped only
   if it corresponds to exactly one HS2012 code *and* that HS2012 code corresponds back to
   exactly one code. Splits and merges are dropped with `hs_concordance_ambiguous`. This
   is the rule in `src/beod/tariffs/concordance.py`, and no change to it is proposed.

How much this rule loses: the UNSD note on HS2022 (August 2022) counts 3,714 one-to-one
relationships between HS2022 and HS2012 against 10,875 many-to-many ones. The share of
**Bangladesh's export value** in one-to-one codes is not yet known. It must be measured
when the table is loaded, before any coverage claim is made. Terms of use: UNSD says the
tables have "no binding character whatsoever" and that users are free to convert data. No
formal licence was found.

**Which HS edition each country applied in each year is not verified for any country.**
The common pattern (HS2012 from 2012, HS2017 from 2017, HS2022 from 2022) must be checked
per country from the national source before step 2 is run. A year assigned to the wrong
edition would map codes wrongly without any visible error.

| Territory | Authoritative source for MFN and preferential rates, by line and year | National line | Years available | Verification |
|---|---|---|---|---|
| EU27 | **Legal text:** the Combined Nomenclature, Annex I to Reg. (EEC) 2658/87, replaced each year by a Commission Implementing Regulation (EUR-Lex). **Preferential rates:** TARIC, queried by reference date (https://ec.europa.eu/taxation_customs/dds2/taric/taric_consultation.jsp), with a full-database download. | CN 8-digit (TARIC 10) | CN regulations exist for every year; TARIC queries by date | CN regulations for 2018-2022 verified on EUR-Lex 2026-12-11 (`tariff_next_round.md`); TARIC page opened |
| United States | USITC Harmonized Tariff Schedule (https://hts.usitc.gov) and its archive of editions back to 1989. The "Special" column holds programme rates. Additional duties under Sections 232/301/122 sit in Chapter 99. | HTS 8-digit (10 statistical) | Archive back to 1989 | Search snippet only (403) |
| United Kingdom | UK Trade Tariff and its API (https://www.trade-tariff.service.gov.uk), which accepts date queries. | 10-digit commodity code | From 2021 only. Before that, the UK applied the EU tariff, so 2012-2020 uses the EU source. | Snippet only (403) |
| India | First Schedule to the Customs Tariff Act 1975 (CBIC), plus customs notifications for preferential rates (e.g. 99/2011-Customs for SAFTA LDCs). | 8-digit tariff item | No official archive found | Not reached |
| Canada | CBSA Customs Tariff (departmental consolidation). The CBSA archive has 2018-2025. Editions for 2012-2014 are PDFs on publications.gc.ca. | 8-digit tariff item | Archive 2018-2025 opened; earlier years from snippets | Partly opened |
| Japan | Japan Customs tariff schedule (https://www.customs.go.jp/english/tariff/), dated versions from 1 April 2007 to 3 December 2026. | 9-digit statistical code | 2007 onward | Opened |
| China | Customs Tariff Commission of the State Council: the annual tariff adjustment plan (MFN, provisional, conventional/FTA and LDC special preferential rates). | 8-digit | Annual plans; back to 2012 not confirmed | Snippet only |
| Switzerland | Tares (FOCBS/BAZG); free Excel delivery on request, stated to be "non-binding". | 8-digit | Date search; how far back not confirmed | Data page opened |
| Australia | ABF Working Tariff (Schedule 3 to the Customs Tariff Act 1995) and the Act's compilations on legislation.gov.au. | 8-digit plus statistical code | 2012 and 2017 classification pages exist | Snippet only (403) |
| Türkiye | Import Regime Decision and the Turkish Customs Tariff Schedule (GTİP), published each year in the Resmî Gazete; GSP communiqué (İthalat: 2026/6); additional duties under Decision 3351. | GTİP (length not verified) | Annual decrees | GSP communiqué opened; tariff tables (zip) not opened |
| Mexico | LIGIE/TIGIE tariff in the Diario Oficial (DOF); Mexico's own TIGIE 2012↔2020 correlation (DOF 29 June 2022). | 8-digit fracción plus 2-digit NICO | Abrogated versions online | Snippet only. Decree of 29 Dec 2025 opened. |
| Korea | Korea Customs Service tariff database and FTA portal; each code's page lists every rate type with start and end dates. | 10-digit HSK | Per-code history; earliest year not confirmed | Snippet only |

Notes on particular markets:

- **Mexico** reorganised its national lines in 2020 (TIGIE 2020). Step 1 still holds,
  since the first six digits are the HS subheading. Mexico's own correlation table should
  be used only to check line counts, never to map rates.
- **United States:** the HTS line is the legal unit. Statistical suffixes carry no
  separate rate and are not averaged.
- **United Kingdom:** for 2012-2020 the UK row uses EU rates. The register records
  `uk_applied_eu_tariff` as the basis, so it is never read as a UK publication.
- **Secondary sources stay secondary.** The WTO Integrated Database holds preferential
  rates only "if available" and as members notify them, and raw downloads are restricted
  to member governments. WITS help (seen in a search snippet) says WITS **substitutes MFN
  when a preferential rate is missing**. So WITS preferential averages must never be
  treated as observed preferential rates. That would break the rule against falling back
  to MFN. WITS MFN rates stay usable as a cross-check, as in Step 1 of
  `tariff_next_round.md`.

---

## 2. The preference-regime register

### Design

One row per **destination × beneficiary × regime**, held in a new file such as
`data/external/tariffs/regime_register.csv`. It is a plain, reviewable table. A new file
is a design change, so this needs the owner's approval.

| Column | Content |
|---|---|
| `regime_id` | Stable key, e.g. `EU_EBA_BGD` |
| `destination` | Territory code (EUN, USA, GBR, ...) |
| `beneficiary_iso3` | BGD or a competitor |
| `regime_type` | `mfn`, `ldc_scheme`, `gsp`, `gsp_plus`, `fta`, `additional_duty`, `restriction_note` |
| `regime_name` | Name as the legal text gives it |
| `start_date`, `end_date` | ISO dates. An end date that no text sets is left empty, never guessed. |
| `end_date_basis` | `legal_text`, `policy_statement`, `inferred_from_rule`, `unresolved` |
| `status` | `in_force`, `signed_not_in_force`, `concluded_not_signed`, `under_negotiation`, `hypothetical`, `expired` |
| `product_scope_note` | e.g. "apparel S-11a/S-11b excluded", "chapters 1-24, 35, 38 only" |
| `legal_source` | Instrument and article, e.g. "Reg. (EU) 2026/1395 Art. 17(2)" |
| `source_url`, `date_read`, `quote` | Evidence for the row |
| `verification` | Levels as above. Only `verified_official` rows enter computations. |

The `additional_duty` type is new. It is needed because in some markets Bangladesh's
standing against a competitor now depends mainly on duties *added* to MFN, not on
preferences. Examples: US Section 301, Mexico's non-FTA rates (which are general rates,
not additional duties) and Türkiye's additional duties. **Whether to include additional
duties is a decision for the owner** (see the questions at the end). `restriction_note`
records non-tariff measures, such as India's port restrictions, as notes only. It never
feeds a rate. Non-tariff measures belong to the separate NTM feasibility audit.

### Bangladesh's own rows

"Before" means today (Bangladesh is an LDC). "Transition" is what each market's own rule
gives after graduation on **24 November 2029**. "After" is the successor treatment.

| Destination | Before graduation (now) | Transition after 24 Nov 2029 | Afterwards | Verification and source |
|---|---|---|---|---|
| **EU** | EBA: CCT duties "suspended entirely" for Ch. 1-97 except Ch. 93 (Reg. 978/2012 Art. 18(1); same wording in Reg. (EU) 2026/1395 Art. 18, which applies from 1 Jan 2027). BD listed in Annex I of 2026/1395 as EBA, with no transition footnote. | **Under 2026/1395 Art. 17(2): three years "from the date on which the EBA beneficiary country no longer fulfils that condition"**, so about 24 Nov 2032. The Commission's practice under 978/2012 was to count from the delegated act and round to 1 January (e.g. São Tomé: graduated 13 Dec 2024, exits 1 Jan 2029). No delegated act for BD found; no post-extension EU date published. **End date: `inferred_from_rule`, unresolved.** | Standard GSP, unless BD obtains GSP+ (JOIN(2026) 16: graduates "will then likely move to the Standard GSP arrangement unless they successfully apply for the more beneficial GSP+ status"). Standard GSP on S-11a/S-11b: 20% cut from MFN. **Art. 33 safeguard:** standard GSP *and* GSP+ textile/apparel preferences are removed if the country's share exceeds 37% (Annex IV). This does not apply to EBA countries. Whether BD has applied for GSP+: unverified. | 978/2012 texts `verified_official` (2026-12-11). 2026/1395 articles `verified_copy` (EUR-Lex mirror and Council text PE-CONS 3/1/26 REV 1); re-read on EUR-Lex. JOIN(2026) 16 `verified_official` (Council ST 12037/26). |
| **United Kingdom** | DCTS Comprehensive Preferences: 0% on all products except arms and ammunition. SI 2023/561. | "When a country graduates from LDC status, its transition period before moving to Enhanced Preferences is 3 years" (gov.uk guidance). Applied to Bhutan from its UN date (graduated 13 Dec 2023, transition ends 13 Dec 2026). For BD: about 24 Nov 2032 (`inferred_from_rule`). | Enhanced Preferences (0% on about 92% of lines) if BD is judged economically vulnerable, otherwise Standard. Whether apparel (Ch. 61-62) is in the 0% set of Enhanced: **unverified**. Goods graduation applies only to the Standard tier. | Rule `verified_official` (gov.uk guidance PDF; Bhutan notice 4 Sep 2026). The regulation number inside SI 2023/561 is unverified. |
| **United States** | No preference. BD's GSP designation was suspended by Proclamation 8997 (27 Jun 2013), and US GSP itself expired on 31 Dec 2020 and has not been renewed (CBP page modified 6 Aug 2026). | None: graduation changes nothing in the US. | MFN. Additional duty rows below. | `verified_official` (govinfo; CBP). No check for a renewal between Aug and Dec 2026 (congress.gov 403). |
| **India** | SAFTA LDC duty-free access (Customs Notification 99/2011-Customs). SAFTA defines LDCs by UN designation (Art. 1(3)). | **None found.** SAFTA's only graduation clause is for Maldives (Art. 12). | SAFTA non-LDC treatment (**inference**); APTA non-LDC concessions. **Unresolved.** | SAFTA text `verified_copy`; notification 99/2011 **unverified** (CBIC not reached). |
| **Canada** | LDCT; BD is also GPT-eligible. | "an additional three-year period to retain full tariff benefits": a **stated policy intention** of Finance Canada, not found in law. About 24 Nov 2032 (`policy_statement`). | GPT, which excludes most apparel and footwear, so MFN for those. GPT and LDCT are renewed to 31 Dec 2034. | `verified_official` (Finance Canada page; RIAS SOR/2023-207). Customs Tariff ss. 33-40 not read (Justice Laws 403); one version of s. 40 may have been amended around June 2026. |
| **Japan** | LDC special preferential treatment: duty-free, quota-free. BD is the largest user (¥201.3 bn, 26.7% of preferential imports, FY2022). | Since 1 Apr 2025, Japan *may* keep LDC preferences for up to 3 years after graduation, decided per country. **No decision for BD found. Unresolved.** | General GSP (apparel coverage not checked). Japan-Bangladesh EPA signed 6 Feb 2026 and before the Diet; not in force (see below). | `verified_official` (MOF and MOFA documents; House of Councillors bill summary). |
| **China** | Zero tariff on 100% of tariff lines for LDCs with diplomatic ties, from 1 Dec 2024 (Tariff Commission Announcement 2024 No. 9). BD's coverage confirmed in the joint communiqué of 26 Jun 2026. | **No instrument found.** The "until 2028" claim is press only; an ambassador spoke of a "transitional period beyond 2026" (2024). **Unresolved.** | APTA non-LDC concessions, otherwise MFN. A China-Bangladesh FTA is agreed to be launched (Mar 2025); whether talks have started is unverified. | Announcement and communiqué `verified_official`; transition `secondary`. |
| **Switzerland** | LDC: duty-free (SR 632.911 Art. 6(1), Annex 1 col. C, text as at 25 Nov 2026). **But industrial tariffs are zero for every origin since 2024**, and Swiss GSP covers only Ch. 1-24, 35 and 38. | No written rule. Observed: Bhutan and São Tomé are still listed after graduating. **Unresolved.** | GSP for agricultural chapters; MFN zero on industrial goods. | `verified_official` (Fedlex PDF; SECO factsheet). |
| **Australia** | LDC: BD is listed in Customs Tariff Regulations 2004, Sch. 1 Pt 2 Div. 1 (2022 compilation). | Repeated political commitment to keep duty-free access, with no end date (press, latest 25 Nov 2026). No legal instrument found. Div. 2 ("treated as" LDC) is a possible mechanism (**inference**). **Unresolved.** | Unresolved. | Listing `verified_official` (2022 compilation only); commitment `secondary`. |
| **Türkiye** | GSP communiqué İthalat 2026/6 (in force 1 Jan 2026): LDCs 0% (Madde 5(4)). Türkiye aligns with EU arrangements (Madde 10). **BD's listing, and whether its textiles and apparel (S-11a/S-11b) are excluded, rests only on an unofficial copy of the 2019 list. Unverified.** | No rule found. **Unresolved.** | Unresolved. | Communiqué `verified_official`; country list **unverified** (annex zip not opened). |
| **Mexico** | No preference (no GSP). From 1 Jan 2026, general rates raised on 1,463 lines (decree, DOF 29 Dec 2025); most apparel and footwear lines are now 35% (e.g. 6109.10.03, 6204.62.09, 6403.99.99). These apply to countries without a trade agreement with Mexico, which includes BD. | None: graduation changes nothing. | MFN (general rate). | `verified_official` (DOF; SE press release no. 123). Whether 35% on apparel is new or carried over: unverified. |
| **Korea** | LDC preferential tariff (Presidential Decree, version in force 2 Jan 2026). The annex (amended 28 Feb 2025) says preferences for **Nepal, Laos and Bangladesh** apply to imports declared **until 23 November 2029**. | That date was set before the UN extension: it was three years after the old graduation date and now falls the day before the new one. Whether Korea will move it: **unresolved**. | APTA non-LDC, otherwise MFN. Korea-Bangladesh CEPA agreed in principle 4 Aug 2026; not signed per the ministry. | Annex text `verified_official` (law.go.kr); CEPA `verified_official` (MOTIR). |

**Bangladesh's own new agreements.** These can offset erosion, so they belong in the
register too:

| Agreement | Status (2026-12-12) | Source and verification |
|---|---|---|
| Japan-Bangladesh EPA | `signed_not_in_force` (signed 6 Feb 2026; before the Diet) | House of Councillors summary, `verified_official` |
| Korea-Bangladesh CEPA | `concluded_not_signed` (agreed in principle 4 Aug 2026) | MOTIR, `verified_official`; press reports of signature conflict with it |
| US-Bangladesh Agreement on Reciprocal Trade | `signed_not_in_force` (signed 9 Feb 2026; no entry-into-force notice found) | USTR fact sheet and 91 FR 78704, `verified_official` for the signature |
| China-Bangladesh FTA | `under_negotiation`, or not yet launched | MFA joint press release Mar 2025, `verified_official`; launch unverified |
| India-Bangladesh CEPA | `under_negotiation` at most ("early commencement" pledged 2024) | `unverified` |

### Additional duties that now decide Bangladesh's position against competitors

| Destination | Duty | BD | Competitors | Status | Verification |
|---|---|---|---|---|---|
| United States | Section 301 forced-labour duties, from 24 Jul 2026 (91 FR 47318) | 10% | 10%: India, Indonesia, Cambodia, Pakistan, Sri Lanka. 12.5%: Vietnam, China, Türkiye. Nepal not covered. | in force | `verified_official` (govinfo) |
| United States | Textile tariff-rate quotas free of that duty for BD, Cambodia, Indonesia and Malaysia (initial 3 years) | planned | Cambodia, Indonesia | ordered; whether established is unverified | `verified_official` for the order |
| United States | Second Section 301 round ("structural excess capacity"), proposed 25 Nov 2026; BD notice 91 FR 78704 (3 Dec 2026) | up to 18% | Vietnam up to 35% (20% under an agreement); India up to 25% (17%); China up to 20%; Cambodia and Indonesia up to 18% | **proposed only**; hearings from 25 Jan 2027 | `verified_official` |
| United States | IEEPA "reciprocal" tariffs | — | — | **void**: *Learning Resources v. Trump*, decided 20 Feb 2026 ("IEEPA does not authorize the President to impose tariffs"), ended by EO 14389 | `verified_official` |
| Mexico | Non-FTA general rates (above) | 35% on most apparel | Same for all except Vietnam, whose CPTPP-originating goods keep the treaty rate | in force 1 Jan 2026 | `verified_official` |
| Türkiye | Additional customs duty (İGV, Decision 3351) on non-preferential origins | rate for Ch. 61-63 unverified | same | in force; rates unverified | framework `verified_official` |

The 10% Section 122 surcharge (Proclamation 11012, 20 Feb 2026) appears to have lapsed
before 24 July 2026. Its text was not opened, so it is left out until it is read.

### Competitor rows

The competitor sets are those in `config/tariffs.yml`. Their union is Vietnam, India,
Türkiye, Cambodia, Pakistan, China, Indonesia and Nepal. **Sri Lanka, which the brief
names, is not in any configured set.** It is included below because the research covered
it; whether to add it to a set is the owner's call.

Statuses are as at 2026-12-12. Dates are entry into force for that pair unless marked.

**European Union**

| Competitor | Regime | Status | Key dates | Verification |
|---|---|---|---|---|
| Vietnam | EU-Vietnam FTA | in force | signed 30 Jun 2019; in force 1 Aug 2020; Korean-fabric cumulation from 23 Dec 2020 | `verified_official` (DG Trade). The textile rule of origin (double transformation) and staging are not verified: read Protocol 1. |
| India | Standard GSP | in force | continues under 2026/1395 from 1 Jan 2027 | `verified_copy` (Annex I). Whether India's S-11a/S-11b are graduated for 2027 is unverified. |
| India | EU-India FTA | `concluded_not_signed` | concluded 27 Jan 2026; Council decision on signature and provisional application in draft (ST 13080/26, 3 Dec 2026) | `verified_official` for conclusion and draft. **Signature reported for 16 Dec 2026 is unverified: re-check after that date.** |
| Cambodia | EBA, partial withdrawal (garments, footwear, travel goods) | in force | from 12 Aug 2020; carried into 2026/1395 Annex II | `verified_official` (DG Trade) and `verified_copy` |
| Pakistan | GSP+ | in force | deemed GSP+ until 31 Dec 2028; must reapply before 1 Jan 2029 | `verified_copy` (Council text, Art. 51(3)) |
| Sri Lanka | GSP+ | in force | as Pakistan | `verified_copy` |
| Indonesia | Standard GSP | expiring | ends 1 Jan 2027 (no arrangement in 2026/1395) | Annex `verified_copy`; exit date wording from snippet |
| Indonesia | EU-Indonesia CEPA | `signed_not_in_force` | signed 21 Nov 2026; provisional application "likely in early 2027" | `verified_official` (Commission press release) |
| Türkiye | Customs union (Decision 1/95) | in force | 31 Dec 1995; industrial goods duty-free | `verified_official` |
| China | none | — | MFN | GSP absence verified; no-FTA from general knowledge of EU lists, **to confirm** |
| Nepal | EBA | in force | Nepal's graduation also moved to 24 Nov 2029 (A/81/L.8) | `verified_copy`; graduation `verified_official` |

**United Kingdom**

| Competitor | Regime | Status | Key dates | Verification |
|---|---|---|---|---|
| India | UK-India CETA | in force | signed 24 Jul 2025; in force 15 Jul 2026 | `verified_official` (Treaty Series 30 (2026)) |
| India | DCTS Standard; leaving after a 2-year transition; Ch. 62-63 goods-graduated 1 Jan 2026 to 31 Dec 2028 | in force, ending | exit date not stated | `verified_official` |
| Vietnam | UK-Vietnam FTA | in force (gov.uk lists "provisional application") | signed 29 Dec 2020 | `verified_official`; formal in-force date unverified |
| Vietnam | CPTPP | in force | UK-Vietnam date (15 Dec 2024) from snippet | partly verified |
| Cambodia, Nepal | DCTS Comprehensive | in force | 19 Jun 2023 | `verified_official` |
| Pakistan, Sri Lanka | DCTS Enhanced | in force | 19 Jun 2023 | `verified_official` |
| Indonesia | DCTS Standard, ending | ends 1 Jan 2027 | | `verified_official` |
| Türkiye | UK-Türkiye FTA | in force; enhanced FTA under negotiation | in force 20 Apr 2021; round 6 Sep-Oct 2026 | `verified_official` |
| China | none | — | MFN | `verified_official` (absent from both lists) |

**United States** (no preferential scheme applies to any competitor; positions come from the duty rows above)

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Cambodia | Agreement on Reciprocal Trade | `signed_not_in_force` (26 Oct 2025) | signature `verified_official`; status from snippet |
| Indonesia | Agreement on Reciprocal Trade | `signed_not_in_force` (19 Feb 2026) | as Cambodia |
| Vietnam | framework / joint statement (26 Oct 2025) | `under_negotiation` | `verified_official` |
| India | framework for an Interim Agreement (6 Feb 2026) | `under_negotiation` | `verified_official` |
| Pakistan, Sri Lanka, China, Türkiye | none | — | `verified_official` (absent from the USTR list) |
| Nepal | Nepal Trade Preference Program | `unverified` (expiry not checked) | `unverified` |

**Canada**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Vietnam | CPTPP | in force 14 Jan 2019 | `verified_official` (GAC; CBSA list) |
| Indonesia | Canada-Indonesia CEPA | in force **1 Dec 2026** (signed 24 Sep 2025) | `verified_official` (CBSA CN 26-31) |
| Vietnam, Cambodia, Indonesia | ASEAN-Canada FTA | `concluded_not_signed` (15 Nov 2026; signing targeted 2027) | `verified_official` |
| India | Canada-India CEPA | `under_negotiation` (7 rounds; release 6 Dec 2026) | `verified_official` |
| Cambodia, Nepal | GPT + LDCT | in force | `verified_official` (CBSA 2026 list) |
| Pakistan, Sri Lanka | GPT only | in force | `verified_official` |
| China, India, Türkiye | MFN only | — | `verified_official` |

**Mexico**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Vietnam | CPTPP | in force for Vietnam 14 Jan 2019 | `verified_official` (DOF) |
| All others (India, China, Türkiye, Cambodia, Pakistan, Sri Lanka, Indonesia, Nepal) | none; non-FTA general rates since 1 Jan 2026 | — | `verified_official` (SE list of 14 FTAs) |

**Japan**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Vietnam | Japan-Vietnam EPA (Oct 2009); AJCEP; CPTPP; RCEP (1 Jan 2022) | in force | EPA `verified_official`; others partly verified |
| Cambodia | AJCEP; RCEP (1 Jan 2022); LDC preference | in force | `verified_official` (Customs list as at 1 Apr 2026) |
| Indonesia | Japan-Indonesia EPA (Jul 2008); AJCEP; RCEP (2 Jan 2023) | in force | `verified_official`; 2026 amending protocol unverified |
| India | Japan-India CEPA (Aug 2011); general GSP | in force | `verified_official` |
| China | RCEP (1 Jan 2022), the first Japan-China FTA link | in force; China-Japan-Korea FTA under negotiation | partly verified |
| Pakistan, Sri Lanka | general GSP | in force | `verified_official` |
| Nepal | LDC preference | in force | `verified_official` |
| Türkiye | Japan-Türkiye EPA negotiations | `unverified` | `unverified` |

**Republic of Korea**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Vietnam | Korea-Vietnam FTA (20 Dec 2015); AKFTA; RCEP (1 Feb 2022) | in force | `verified_official` (WTO; FTA portal) |
| Cambodia | Korea-Cambodia FTA (1 Dec 2022); AKFTA; RCEP; LDC preference until 18 Dec 2032 | in force | `verified_official` |
| Indonesia | Korea-Indonesia CEPA (1 Jan 2023); AKFTA; RCEP | in force | `verified_official` |
| India | Korea-India CEPA (1 Jan 2010); APTA | in force | `verified_official` |
| China | Korea-China FTA (20 Dec 2015); RCEP; APTA | in force | `verified_official` |
| Türkiye | Korea-Türkiye FTA (goods, 1 May 2013) | in force | `verified_official` |
| Pakistan | Korea-Pakistan CEPA | `under_negotiation` | `verified_official` |
| Sri Lanka | APTA | in force | partly verified |
| Nepal | LDC preference until 23 Nov 2029 | in force | `verified_official` |

**Australia**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Vietnam | AANZFTA and its upgrade (21 Apr 2025); CPTPP; RCEP | in force | partly verified (NZ MFAT; WTO; RCEP Secretariat) |
| Cambodia | AANZFTA and upgrade; RCEP | in force | partly verified |
| Indonesia | IA-CEPA (5 Jul 2020); AANZFTA (upgrade not ratified by Indonesia); RCEP (2 Jan 2023) | in force | `verified_official` (WTO) |
| India | Australia-India ECTA (29 Dec 2022) | in force | `verified_official` |
| India | Australia-India CECA | `under_negotiation` | `verified_official` |
| China | ChAFTA (20 Dec 2015); RCEP | in force | `verified_official` |
| Pakistan, Sri Lanka, Türkiye | none notified | — | `verified_official` (WTO) |
| Cambodia, Nepal | LDC preference | `unverified` | `unverified` |

**India** (Bangladesh's rivals in India's market)

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Vietnam, Cambodia, Indonesia | ASEAN-India Trade in Goods Agreement (1 Jan 2010); review under way | in force | partly verified |
| Sri Lanka | India-Sri Lanka FTA; SAFTA; APTA | in force | partly verified (dates from snippet) |
| Nepal | India-Nepal Treaty of Trade; SAFTA | in force | partly verified |
| China | APTA | in force | partly verified |
| Pakistan | SAFTA listed in force, but **all imports from Pakistan banned since May 2025** (FTP para 2.20A) | in force on paper; no effect | `verified_official` (DGFT FTP text) |
| Türkiye | none | — | `verified_official` (WTO) |
| Cambodia, Nepal | DFTP for LDCs | `unverified` | `unverified` |

India's own restrictions on imports *from Bangladesh* (DGFT Notification 07/2025-26:
garments only through the Nhava Sheva and Kolkata seaports; jute products later limited
to Nhava Sheva) are recorded as `restriction_note` and passed to the NTM audit. Whether
they are still in force in December 2026 is unverified.

**China**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Vietnam, Cambodia, Indonesia | ASEAN-China FTA; 3.0 upgrade in force 1 Dec 2026; RCEP | in force | partly verified (MOFCOM; which members have 3.0 in force is not stated) |
| Cambodia | China-Cambodia FTA (1 Jan 2022); LDC zero tariff | in force | `verified_official` |
| Pakistan | China-Pakistan FTA, Phase II (1 Dec 2019) | in force | `verified_official` |
| India | APTA | in force | `verified_official` |
| Sri Lanka | China-Sri Lanka FTA | `under_negotiation` (APTA in force) | `verified_official` |
| Nepal | LDC zero tariff | in force | covered by the general announcement (no country list) |
| Türkiye | none | — | `verified_official` |

**Switzerland**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| India | EFTA-India TEPA (1 Oct 2025) | in force | `verified_official` (EFTA) |
| Indonesia | EFTA-Indonesia CEPA (1 Nov 2021) | in force | `verified_official` |
| Vietnam | EFTA-Vietnam FTA | `signed_not_in_force` (18 Oct 2026) | `verified_official` |
| China | Switzerland-China FTA (1 Jul 2014); upgrade protocol signed 30 Oct 2026 | in force; protocol `signed_not_in_force` | `verified_official` |
| Türkiye | modernised EFTA-Türkiye FTA (1 Oct 2021) | in force | `verified_official` |
| Pakistan | joint declaration only | — | `verified_official` |
| Sri Lanka, Cambodia, Nepal | Swiss GSP / LDC listing | `unverified` | `unverified` |

For industrial goods, including all apparel, none of these rows changes a rate from 2024
on, because Switzerland's industrial tariffs are zero for every origin. They still matter
for agricultural chapters and for BACI years before 2024.

**Türkiye**

| Competitor | Regime | Status | Verification |
|---|---|---|---|
| Pakistan | Türkiye-Pakistan Trade in Goods Agreement (1 May 2023) | in force | `verified_official` (Ministry of Trade) |
| Indonesia | Türkiye-Indonesia CEPA | `under_negotiation` (ministry page dated 2024) | partly verified |
| Vietnam, India, China, Sri Lanka, Cambodia, Nepal | no FTA; GSP/LDC listings not opened | — | no-FTA `verified_official`; GSP listings `unverified` |

Rows still to clear before any computation, roughly in order of weight:

1. EU-India signature date.
2. The EU-Vietnam textile rule of origin.
3. EUR-Lex readings of 2026/1395.
4. Türkiye's GSP country annex and İGV rates.
5. India's notification 99/2011.
6. Australia's current LDC list.
7. Japan-Türkiye.
8. The US Nepal programme.
9. Whether the US textile quotas have been established.

---

## 3. Scenarios built from the register

Each scenario is a **set of register rows** selected by status and date. It is applied to
the latest published tariff schedules. **A scenario is not a forecast.** It says what the
duty would be if the selected legal texts applied and nothing else changed.

| Scenario | Reference date | Bangladesh rows | Competitor rows |
|---|---|---|---|
| **(a) Today** | 2026-12-12 | In force today: LDC treatment everywhere | In force on 2026-12-12 |
| **(b) After graduation and transitions** | per market: the day after BD's last LDC-based treatment ends; common summary date **2033-01-01** | The successor treatment from the "Afterwards" column, only where `verified_official`. Otherwise the row is left **missing, with status `successor_unresolved`**. | As in (a): unchanged, so that (b) minus (a) isolates the Bangladesh side |
| **(c) (b) plus competitor agreements in force or signed** | as (b) | As (b) | Adds rows `in_force` at the reference date (including scheduled exits, e.g. Indonesia leaving EU GSP, India leaving UK DCTS) and `signed_not_in_force` |
| **(d) (c) plus agreements under negotiation** | as (b) | As (c) | Adds `concluded_not_signed` and `under_negotiation`, with each row's rates from its published offer where one exists. **Labelled `hypothetical` in every file, column and chart.** |

Rules for building them:

- **No assumed successor rate.** Where a market has not published what follows
  Bangladesh's LDC treatment (China, India, Australia, Switzerland, Türkiye, Korea after
  23 Nov 2029, Japan's discretionary extension), scenario (b) carries no rate and no
  margin for that market. It is reported as unresolved, never as MFN.
- **Code that needs the owner's decision.** `graduation_impact` in
  `src/beod/tariffs/indicators.py` currently fills a missing post-graduation rate with the
  MFN rate, flagged `assumed_mfn_no_successor_published`. Its docstring defends this as
  "the legal floor". It sits uneasily with the standing rule never to fall back from a
  missing preferential rate to MFN. I propose to remove the fallback and return the
  status `successor_unresolved` instead. The function is not changed here.
- **MFN as the successor needs a legal basis.** It is used only where the legal text
  shows that MFN is what applies, for example the US (no scheme) or Canadian apparel after
  LDCT (GPT excludes it). That is then a sourced row, not a fallback.
- **Variants within (b), where a market's own law forks:**
  - EU: (b1) standard GSP, (b2) GSP+. Under both, the Art. 33 safeguard (37% share for
    S-11a/S-11b) can remove apparel preferences. So each variant reports whether
    Bangladesh's share exceeds 37%, computed from BACI as `CALCULATED`.
  - UK: Enhanced or Standard tier.
  - Each variant is a row value, not a new scenario letter.
- **Future rates are their own value class.** A staging schedule in a signed agreement
  (e.g. EU-Vietnam phase-out "by 2027" or "by November 2030") gives a *legal* future rate.
  It is not a published applied rate. I propose to record it as `LEGAL_SCHEDULE`, kept
  apart from `OFFICIAL` (published applied rate) and `CALCULATED` (engine-derived), in
  the same spirit as `LEGAL_ENTITLEMENT` in `tariff_next_round.md`.
- **Bangladesh's own agreements** (Japan EPA signed, Korea CEPA concluded, US ART signed)
  would raise BD's preferences, so they are a third side. I propose to add them in (c)
  (signed) and (d) (concluded or under negotiation), reported in their own column. That
  way the decomposition reads: Bangladesh loses, competitors gain, Bangladesh's own deals
  offset. The brief defines (c) and (d) by competitor agreements only, so this needs the
  owner's yes.
- **Additional duties** (US Section 301, Türkiye's İGV): if the owner includes them, rows
  in force enter (a) to (d). The proposed second US Section 301 round is a proposed
  measure, not an agreement. I propose to show it only as a labelled sensitivity next to
  (d), never inside (c).

What (b) shows, market by market, before any number is computed:

- **No graduation effect** in the US and Mexico, which give no LDC preference.
- **Mostly irrelevant for apparel** in Switzerland, where industrial tariffs are zero for
  everyone.
- **Earliest legally dated loss: Korea**, where the annex ends BD's preference on
  23 Nov 2029.
- **About November 2032** in the EU, UK and Canada.
- **Unresolved** in India, China, Japan, Australia and Türkiye.

---

## 4. The output

### Detail table: product × destination × competitor × scenario

Private until the reconciliation gate passes. All names are within Stata's 32-character
limit.

| Variable | Class | Meaning |
|---|---|---|
| `hs6`, `destination`, `competitor_iso3`, `scenario`, `scenario_ref_date` | key | `scenario` is a, b, c or d, plus a variant such as `b1` |
| `bd_rate_pct`, `bd_rate_class`, `bd_rate_status`, `bd_regime_id` | OFFICIAL / LEGAL_* | Bangladesh's applicable duty, its value class, status and register row |
| `comp_rate_pct`, `comp_rate_class`, `comp_rate_status`, `comp_regime_id` | OFFICIAL / LEGAL_* | Same for the competitor |
| `bd_add_duty_pct`, `comp_add_duty_pct` | OFFICIAL | Additional duties, only if the owner approves them |
| `margin_vs_comp_pp` | CALCULATED | competitor's total duty minus Bangladesh's, in points. **Positive means Bangladesh is better off.** It is the existing engine's `tariff_gap_vs_competitor_pp` with the sign reversed; the docs must say so. |
| `margin_status` | CALCULATED | `computed` only if both legs are usable; otherwise the reason (`successor_unresolved`, `no_official_rate`, `hs_concordance_ambiguous`, ...) |
| `bd_pref_margin_pp` | CALCULATED | MFN minus Bangladesh's rate: what Bangladesh's own preference is worth |
| `low_margin_flag` | CALCULATED | Section 5 |
| `dest_imports_usd`, `bd_share_dest_pct`, `comp_share_dest_pct`, `baci_year` | CALCULATED from BACI | Scale. Destination imports from the world; for the EU, extra-EU imports only. |
| `is_hypothetical` | flag | 1 for every row in (d) and the US sensitivity |

The existing `competitor_gaps` function already makes the core comparison and refuses
non-observed legs. The new work is (i) taking rates from register rows rather than from a
single "applicable" rate, and (ii) looping over scenarios.

### Summary: who loses margin, and from which side

For each product × destination × competitor:

- `chg_bd_side_pp` = margin in (b) minus margin in (a): the Bangladesh side.
- `chg_comp_side_pp` = margin in (c) minus margin in (b): the competitor side.
- `chg_bd_own_pp` = Bangladesh's own agreements in (c), if approved.
- `chg_hypo_pp` = margin in (d) minus margin in (c): hypothetical.

Then rank markets and products by `trade_wtd_chg_bd_side` and `trade_wtd_chg_comp_side`.
These are the change in points times Bangladesh's exports of that product to that market
(BACI 2024, with the 2022-24 average alongside). This is a measure of *how much trade sits
behind the lost margin*, **not an estimate of lost exports**. Each ranking also shows the
number of competitors behind the change and the share of rows with `margin_status` other
than `computed`. That way a market that looks safe only because its rows are unresolved
cannot top the "safe" list.

### What the scale columns look like

A one-off check on BACI 2024 (script `scale.py` in the shared notes folder; not part of
the build) shows why both sides matter. Shares are % of the destination's imports of that
HS6.

| HS6 | Destination | Imports USD m | BGD | VNM | IND | CHN | TUR | KHM | PAK |
|---|---|---|---|---|---|---|---|---|---|
| 610910 T-shirts, cotton | EU27 (extra-EU) | 9,557.6 | 50.8 | 3.0 | 8.1 | 6.6 | 13.8 | 1.6 | 2.6 |
| 610910 | USA | 5,024.5 | 10.7 | 6.3 | 8.8 | 7.1 | 1.1 | 1.6 | 3.1 |
| 610910 | GBR | 1,479.3 | 40.2 | 3.9 | 8.2 | 5.2 | 13.0 | 1.5 | 4.0 |
| 610910 | JPN | 1,392.0 | 11.2 | 27.7 | 0.8 | 34.1 | 0.3 | 7.5 | 0.4 |
| 620342 Men's trousers, cotton | EU27 (extra-EU) | 8,037.4 | 38.8 | 2.2 | 3.1 | 6.9 | 10.3 | 1.8 | 16.6 |
| 620342 | USA | 4,428.6 | 34.5 | 8.8 | 2.7 | 6.9 | 1.0 | 2.5 | 8.8 |
| 620342 | CAN | 439.4 | 37.5 | 5.5 | 1.7 | 10.2 | 2.0 | 7.5 | 7.2 |
| 620462 Women's trousers, cotton | JPN | 646.8 | 14.4 | 4.1 | 1.6 | 39.0 | 1.2 | 22.1 | 0.9 |

**Competitor sets.** This check bears on how the sets in `config/tariffs.yml` are chosen.
No change is proposed without the owner's decision.

- **Knitwear** (configured product 610910; set VNM, IND, TUR, KHM) has no Pakistan.
  Pakistan has 2.6% of EU imports of 610910, and 7.5% of 611020, which is not a
  configured product.
- **Woven apparel** (configured product 620342; set VNM, IND, PAK, CHN) already includes
  Pakistan. It has no Cambodia, which has 7.6% of EU and 22.1% of Japanese imports of
  620462 (not a configured product).
- **Sri Lanka** is in no set.

One option is a rule: per product and destination, take every candidate supplier with at
least, say, 2% of imports, capped at five. That is a method change for the owner to
decide.

---

## 5. The low-margin flag

### Proposed threshold

The flag is set on **Bangladesh's own preference margin** (`bd_pref_margin_pp`, MFN minus
Bangladesh's rate). It has two levels:

- `low_margin_flag = 2` when the margin is **below 2 points**: below the lowest published
  estimate of compliance costs.
- `low_margin_flag = 1` when it is **2 to below 4.5 points**: within the published range,
  and below the often-quoted threshold.
- `0` otherwise.

The reasons, all from Keck & Lendle (2012), "New evidence on preference utilization", WTO
Staff Working Paper ERSD-2012-12 (opened on wto.org):

- Its literature review cites a threshold preference margin of **4-4.5%** (Francois et al.
  2006; Manchin 2006). Exporters below it tend not to claim preferences.
- It reports a range of compliance-cost estimates of **2-6%** (Bureau et al. 2007), and
  6% on average for NAFTA (Anson et al. 2005).
- Its own finding cuts against these figures: utilisation is high even at small margins,
  and costs look mainly **fixed**, about USD 14 to USD 1,500 per consignment. A fixed cost
  matters more for small shipments than for large ones, and BACI does not show shipment
  size. So the flag is a warning that the margin may not be worth claiming, not a finding
  that it is not claimed.

Francois et al., Manchin's own number and Bureau et al. were read only as cited by Keck
and Lendle, not in their own texts. They should be read before the thresholds are fixed.

The same flag should be computed for each **competitor's** preference over MFN. A rival's
FTA preference with strict origin rules (EU-Vietnam's fabric rule, for example) may also
go unused, and that changes how far the competitor side really bites.

### Published utilisation statistics that could replace the flag

| Destination | Source | Level of detail | Bangladesh? | Verification |
|---|---|---|---|---|
| EU | Joint Report on the GSP 2023-2025, JOIN(2026) 16 (16 Jul 2026) | country × GSP section | Yes: Bangladesh used EBA on EUR 19 bn of EU imports in 2024, "with a strong utilisation rate of 96 %". EBA-wide: 94.6% (2022), 88.4% (2023), 94.5% (2024). | `verified_official` |
| EU | Eurostat Comext, imports by tariff regime (Statistics Explained cites dataset DS-059339) | likely CN8 × partner | likely | dataset code and detail **unverified** |
| UK | DBT official statistics, "Preference utilisation of UK trade in goods" | from 2021; HS2 chapter at the finest | Bangladesh row not confirmed | technical annex opened |
| US | Census Special Programs Databank: monthly, 2010-2025, HTS 10-digit, programme indicator and rate provision | line level | Yes, but BD has had no US preference since 2013, so this shows non-use by design | opened |
| Japan | Government presentation to UNCTAD (Nov 2024): LDC utilisation 87.84% (FY2020) to 90.41% (FY2023) | country table | Yes, but the Bangladesh figure must be read off the slide by eye | opened; BD figure **unverified** |
| WTO | Committee on Rules of Origin: members notify tariff-line import data by regime (Nairobi Decision para 4.3); status in G/RO/W/163 | tariff line by scheme | in principle | snippets only; underlying IDB access restricted |
| Canada, Australia, Switzerland, India, China, Korea, Türkiye, Mexico | no public series found | — | — | not found |

Where observed utilisation exists at a fine enough level (EU Comext, if confirmed), it
should be shown **next to** the flag rather than replacing it silently. It would be a
separate `OFFICIAL` column, `pref_utilisation_pct`, carrying its source and year.

---

## 6. Pilot order

**Destinations, in this order:**

1. **EU.** It takes 52.4% of Bangladesh's exports in 2024, and its legal texts are the
   best verified (978/2012 and the CN regulations on EUR-Lex; 2026/1395 via the Council
   text). TARIC gives dated preferential rates, and the GSP report gives Bangladesh's
   utilisation. Both sides of the lesson are live here: EBA ends after a transition, while
   Vietnam's FTA is already in force, India's FTA is concluded, Indonesia's CEPA is signed,
   Pakistan and Sri Lanka hold GSP+ to 2028, and Cambodia's partial withdrawal continues.
2. **United Kingdom** (7.1%). The transition rule is verified and the dated tariff API
   exists. A competitor gain has *already happened*: the UK-India CETA has been in force
   since 15 Jul 2026. This is the cleanest test of the competitor side.
3. **Canada** (2.7%) and **Japan** (2.6%). Canada's beneficiary lists are verified and
   Canada-Indonesia entered into force on 1 Dec 2026. Japan adds Bangladesh's own signed
   EPA (the offsetting side) and a discretionary transition that tests the
   `successor_unresolved` path.
4. **United States** (14.8%) comes after the owner decides on additional duties. With no
   preferences on either side, the US margin is entirely Section 301 duties (BD 10%;
   Vietnam, China and Türkiye 12.5%), and the second Section 301 round is still a
   proposal.

**Products: ten HS6 codes.** The five largest Bangladesh exports in 2024 (610910, 620342,
611020, 620462, 611030) together make 42.3% of exports
(`data/derived/annual/year=2024/bd_flows.parquet`). Add the five other products already
in the pilot config (420221, 640399, 530310, 871200, 300490). These keep the leather,
footwear, jute, bicycle and pharmaceutical sectors and their competitor sets in the test.
The second wave extends to the top 50 HS6, which cover 82.3% of 2024 exports.

**Why this order:** do the largest markets first, where the legal texts are already
verified. Then test the two sides separately: the UK for the competitor side, Japan for
the unresolved path. Leave the market whose rules are in flux until its rules settle.

**Prerequisites, in order:**

1. Step 3 of `tariff_next_round.md` (HS correspondence), and measuring Bangladesh's
   export share in one-to-one codes.
2. Verify each pilot market's HS edition by year.
3. Bring the pilot rows of the register to `verified_official`.
4. The owner's decisions below.

---

## Decisions for the owner

1. **Graduation date in config.** Replace the `graduation_scenarios` block in
   `config/tariffs.yml` with the 24 Nov 2029 date and its sources (A/81/L.8; GA/12802).
2. **Coverage:** twelve territories (Korea included), with the UAE noted as missing from
   BACI 2024 but not added.
3. **Register file and columns** as in Section 2, including the levels and the rule that
   only `verified_official` rows compute.
4. **Additional duties** (`additional_duty` rows: US Section 301, Türkiye's İGV) in or
   out. Show the proposed second Section 301 round only as a sensitivity.
5. **Remove the MFN default** in `graduation_impact` and report `successor_unresolved`.
6. **Value classes** `LEGAL_SCHEDULE` (and `LEGAL_ENTITLEMENT` from the earlier proposal).
7. **Bangladesh's own agreements** as a third side in (c) and (d).
8. **Low-margin thresholds** of 2 and 4.5 points, after reading the cited primary papers.
9. **Competitor sets:** keep as configured, add Pakistan to Knitwear and Cambodia to
   Woven, add Sri Lanka, or adopt a share rule.
10. **Timing.** CLAUDE.md says no new modules or features in this round. This proposal is
    tariff-layer work for the next round unless the owner says otherwise.

## Sources read for this proposal (2026-12-12)

Read directly in this session:

- UN, A/81/L.8 (docs.un.org), and press release GA/12802 (press.un.org).

From the research notes (shared notes folder, `research_1` to `research_6`; each item
there carries its URL, date and quote):

- UN: A/RES/76/8; UN transcript of the 29 Oct 2026 plenary.
- EU: Council PE-CONS 3/1/26 REV 1 (Reg. (EU) 2026/1395); JOIN(2026) 16 (Council
  ST 12037/26); Council ST 13080/26; C(2025) 6479; Commission press release IP/26/2532;
  DG Trade country pages.
- UK: gov.uk DCTS guidance, tier and graduation notices; UK-India CETA (Treaty Series 30
  (2026)); UK-Türkiye FTA (Treaty Series 24 (2025)).
- US: Proclamation 8997; CBP GSP page; *Learning Resources v. Trump* (supremecourt.gov);
  EO 14389; 91 FR 47318; 91 FR 78704; USTR fact sheets and agreement list.
- Canada: Finance Canada preference page; RIAS SOR/2023-207; CBSA Customs Tariff 2026
  country list; CBSA CN 26-31; GAC releases.
- Mexico: DOF 29 Dec 2025 (code 5777376); SE press release no. 123; SE list of FTAs.
- Japan: MOF 財政金融統計月報 No. 876; MOFA request to MOF (FY2025); House of Councillors
  bill summary 222; Japan Customs GSP beneficiary list.
- China: Tariff Commission Announcement 2024 No. 9; China-Bangladesh joint communiqué
  (26 Jun 2026); MFA joint press release (28 Mar 2025); MOFCOM FTA pages.
- Korea: law.go.kr LDC decree and annex; MOTIR press release (4 Aug 2026); Korea FTA
  portal.
- Australia: Customs Tariff Regulations 2004 (2022 compilation).
- Switzerland: SR 632.911 (Fedlex PDF, as at 25 Nov 2026); SECO and BAZG GSP notes; EFTA
  and SECO FTA pages.
- Türkiye: Resmî Gazete 31 Dec 2025 (İthalat 2026/6); Ministry of Trade FTA pages.
- India: DGFT Notification 07/2025-26 (Gazette of India); DGFT FTP chapter 2; SAFTA and
  APTA texts (repository copies).
- Other: WTO RTA database member pages; RCEP Secretariat list; WTO IDB pages; WITS help;
  UNSD HS2022 correspondence note; Keck & Lendle (2012), WTO ERSD-2012-12.

## Owner's decisions (2026-12-24)

1. **Graduation date in config: done.** `config/tariffs.yml` now carries 24 November
   2029 (commit 53dc8aa).
2. **Timing (decision 10):** next round, not this one.
3. **MFN default (decision 5): yes.** Remove the MFN default in `graduation_impact` and
   report `successor_unresolved` instead.
4. **Competitor sets (decision 9):** add Pakistan to the Knitwear set. The other options
   (Cambodia in Woven, Sri Lanka, a share rule) were not chosen.
5. **Additional duties (decision 4):** US Section 301 is shown only as a sensitivity.
   Note: the proposal had put the existing Section 301 duties in the main run and only the
   proposed second round as a sensitivity. Confirm which is meant before building.
6. **Low-margin thresholds (decision 8):** on hold until the cited primary papers are read.
7. **Still open:** decisions 2 (coverage), 3 (register), 6 (value classes) and 7
   (Bangladesh's own agreements).
