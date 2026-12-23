# Proposal: making the tariff reconciliation gate meaningful (next round)

> **Owner's decision (2026-12-24): Approved for the next round.** See "Owner's decisions (2026-12-24)" at the end.

Status: **proposal for the owner's decision. Nothing here is implemented.** Drafted
2026-12-11. In this release the tariff layer stays `pilot_unreconciled` (see
`BUILD_STATUS.md`, Phase 4).

## Where the pilot stands

The WITS fetch of 2026-12-11 returned 175 rows for the seven pilot products in five markets,
2018-2022. All are MFN rates (partner 000). In every market, 2018-2021 are in HS2017 and 2022
is in HS2022; none is in HS2012 (`logs/phase4/fetch_cache_summary.out`). As a result:

- the engine resolves no Bangladesh applicable rate, so the gate, which compares only
  Bangladesh rates, has nothing to compare and fails;
- without an HS correspondence table, every row is dropped before it reaches the engine.

The three steps below are independent. Each says what the gate could check once the step
is done, and what it still could not.

## Step 1 — reconcile the MFN leg against the EU's own legal text

**What.** For the seven pilot products, compare the WITS EU MFN rate with the EU's
conventional (third-country) duty for the same year, taken from that year's Combined
Nomenclature regulation (Annex I to Council Regulation (EEC) No 2658/87). Verified on EUR-Lex
on 2026-12-11 (title and "It shall apply from" clause read directly):

| Year | Regulation | OJ |
|---|---|---|
| 2018 | Commission Implementing Regulation (EU) 2017/1925 of 12 October 2017 | L 282, 31.10.2017 |
| 2019 | Commission Implementing Regulation (EU) 2018/1602 of 11 October 2018 | L 273, 31.10.2018 |
| 2020 | Commission Implementing Regulation (EU) 2019/1776 of 9 October 2019 | L 280, 31.10.2019 |
| 2021 | Commission Implementing Regulation (EU) 2020/1577 of 21 September 2020 | L 361, 30.10.2020 |
| 2022 | Commission Implementing Regulation (EU) 2021/1832 of 12 October 2021 | L 385, 29.10.2021 |

A dated TARIC extract is an alternative, but a TARIC extract is a snapshot of the database
when it was extracted. Whether a current extract still holds measures that ended before 2023
was not confirmed. The CN regulations are dated legal texts, one per year, so they are the
safer benchmark for 2018-2022.

**How, in outline.** Record the conventional duty for each CN8 line under the seven HS6 codes
from Annex I of each regulation, with the regulation number, OJ reference and page as
provenance. A WITS HS6 figure is a simple average over national lines, carrying its line
count (`TOTALNOOFLINES`), so the benchmark should be the simple average of the CN8 duties
under the same HS6, with the number of lines compared against WITS's. Compound or specific
duties are refused by `duty.py`, as now. The comparison can be made in the source
nomenclature (HS2017 for 2018-2021, HS2022 for 2022), so Step 1 does not depend on Step 3.
This needs the gate to accept an MFN comparison, which today it does not: that is the design
change to approve.

**The gate could then check:** that WITS's MFN figure for the EU agrees with the EU's legal
text: same nomenclature, same averaging basis, same line coverage, and no compound duty
silently averaged in.

**It still could not check:** anything about Bangladesh's rate. A correct MFN leg says
nothing about the preference, and the preference margin needs both legs. The other four
markets would each need their own legal source.

## Step 2 — Bangladesh's preferential treatment

### 2a. Test whether WITS returns rates with Bangladesh (050) as partner

**What.** Run the same 35-request plan with partner `050` instead of `000`, archived and
hashed like the MFN fetch. Record the result, whatever it is. The feasibility audit
(`docs/tariff_feasibility_audit.md`, checked 2026-09-23) reports that partner-050 queries
returned 404 for every combination it tried, and that TRAINS records preferences against
beneficiary groups (for example L50, A22). The test has not been repeated since.

**If it returns rates, the gate could check:** the WITS rate for Bangladesh against the
preferential duty the EU publishes for EBA origin (a TARIC tariff-preference measure), for
the years both cover. Those are two independent chains.

**If it returns 404 again:** the WITS preferential leg would need a group-keyed bulk download
or the WITS UI export. That is a separate decision.

**It still could not check:** whether Bangladeshi exporters actually used the preference
(utilisation), or whether their goods met the rules of origin.

### 2b. Record each market's scheme rule from its legal text, as its own value class

**What.** A new value class, for example `LEGAL_ENTITLEMENT`, kept apart from `OFFICIAL`
(published rate) and `CALCULATED` (engine-derived). It would hold the duty a scheme's legal
text entitles a beneficiary to, conditional on rules of origin. It would never carry the
status `observed`, never be used as an applicable rate, and never feed a margin labelled
observed.

**EU, verified on EUR-Lex 2026-12-11.**

- Regulation (EU) No 978/2012, consolidated text of 28.11.2023, Article 18(1): "The Common
  Customs Tariff duties on all products that are listed in Chapters 1 to 97 of the Combined
  Nomenclature, except those in Chapter 93, originating in an EBA beneficiary country, shall
  be suspended entirely."
- Bangladesh (BD) is listed in Annex IV of that consolidated text (beneficiaries of the
  special arrangement for the least-developed countries).
- Article 17(2): a country that no longer meets the LDC condition is removed from Annex IV
  "following a transitional period of three years as from the date on which the delegated
  act entered into force."
- Article 43(3), as amended by Regulation (EU) 2023/2663: "The scheme shall apply until
  31 December 2027. However, the expiry date shall neither apply to the special arrangement
  for the least-developed countries ..."
- Regulation (EU) 2026/1395 of 17 June 2026 (OJ L, 22.6.2026) repeals 978/2012 "with effect
  from 1 January 2027" and "shall apply from 1 January 2027" (some articles earlier). Its
  Article 18 repeats the EBA wording above word for word. It lists Bangladesh (BD) as EBA,
  and provides for removal "following a transitional period of three years from the date on
  which the EBA beneficiary country no longer fulfils that condition."

None of the seven pilot products is in Chapter 93 (they fall in Chapters 30, 42, 53, 61, 62,
64 and 87). So for 2018-2022 the EU legal entitlement for all seven is duty-free, conditional
on rules of origin. The difference in how the two regulations time the transition matters
for the graduation scenarios and should be modelled from the text, not assumed.

**Other markets: sources not yet verified.** The automated checks of 2026-12-11 could not
read the US (Federal Register, CBP), UK (legislation.gov.uk, gov.uk) or Japan (Customs,
MOFA) primary texts. Only Canada was partly confirmed:

- *Canada.* Customs Tariff s.37 (laws-lois.justice.gc.ca, Act current to 2026-11-29): goods
  originating in an LDCT beneficiary "are entitled to the Least Developed Country Tariff
  rates of customs duty"; s.40 sunsets ss.37-39 on 31 December 2034. CBSA's 2026 list of
  countries shows Bangladesh with LDCT; earlier years are not verified. CBSA's LDCT guide
  (modified 2026-08-28): the only goods that cannot enter duty-free are supply-managed
  products (dairy, poultry, eggs).
- *United States, United Kingdom, Japan.* To be verified from primary texts before any
  entry is recorded. Nothing is to be entered from memory.

**The gate could then check:** whether a published duty (TARIC, or WITS if 2a succeeds)
agrees with what the legal text entitles Bangladesh to, product by product. A published
duty above the entitlement would point to an exclusion, a quota or a mapping error.

**It still could not check:** whether the preference was used or the rules of origin were
met. An entitlement is not an observation, and must not be described as one.

## Step 3 — HS correspondence (UN Statistics Division)

**What.** Load the UN Statistics Division correspondence tables HS2017→HS2012 and
HS2022→HS2012 into `data/external/tariffs/hs_correspondence.csv`, in the template's columns.
The engine already maps one-to-one codes only and refuses splits and merges
(`concordance.py`). No change to that rule is proposed. The download location and terms of
use still need to be confirmed when the file is fetched. Whether the seven pilot codes map
one-to-one is not known until the table is loaded.

**The gate could then check:** rates carried into BEOED's HS2012 frame, joined to the BEOED
snapshot, for every pilot code that maps one-to-one.

**It still could not check:** codes that were split or merged between revisions. Those stay
dropped with `hs_concordance_ambiguous`, by design. A split code would need trade weights
the tariff source does not supply.

## Suggested order

1. Step 3 first: it is mechanical, and every other step's output reaches BEOED only through it.
2. Step 1 for the EU. It needs one design change (an MFN comparison in the gate) and gives
   the first real pass/fail.
3. Step 2a: one small, cheap test fetch.
4. Step 2b: EU now (sources verified above), the other markets once their texts are verified.

## Sources read for this proposal (2026-12-11)

- EUR-Lex, CELEX 02012R0978-20231128 (Regulation 978/2012, consolidated 28.11.2023).
- EUR-Lex, CELEX 32023R2663 (Regulation (EU) 2023/2663).
- EUR-Lex, CELEX 32026R1395 (Regulation (EU) 2026/1395).
- EUR-Lex, CELEX 32017R1925, 32018R1602, 32019R1776, 32020R1577, 32021R1832.
- laws-lois.justice.gc.ca, Customs Tariff (Act C-54.011), ss.37-40.
- cbsa-asfc.gc.ca, Customs Tariff 2026 list of countries; LDCT guide.

## Owner's decisions (2026-12-24)

The suggested order is approved: step 3 (HS correspondence) first, then step 1 for the
EU, then 2a, then 2b. Work starts in the next round. Until then the tariff layer stays
`pilot_unreconciled`.
