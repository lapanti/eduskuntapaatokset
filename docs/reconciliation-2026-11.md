# Reconciliation: avoindata snapshot 2026-10-08 vs api.eduskunta.fi, 2026-11-26

The old open-data API (`avoindata.eduskunta.fi`) is being emptied. On 2026-11-26 its
`tables/counts` showed `SaliDBAanestys` 166 rows, `SaliDBAanestysEdustaja` 33 034 and
`SaliDBPuheenvuoro` 4 677; `VaskiData` still had 354 468, and `MemberOfParliament` 2 677. The
database's avoindata votes (10 277, loaded up to 2026-10-08) are no longer reproducible from it.
Before migrating, the database was copied to `data/backup/eduskunta-2026-10-08.db` (SQLite backup
API, `integrity_check` ok, every table's count equal to the source). The untouched original is
kept next to it as `eduskunta-2026-10-08.original.db`. Both files are read-only.

Method: `eduskunta report reconcile` (`reconcile.py`). It reads one `search/dataset` job per
session year 2015–2026 (category `aanestys`, `istuntovpvuosi` exact). Each job's row count equals
`search/count` for the same expression and has no duplicate id. Votes are matched on
(session year, session number, vote number), the API's `id` `"2026-94-5"`, because the new API
has no `AanestysId`. MPs are matched on `person_id` = `henkilonumero`. Nothing in the database was
changed by the comparison.

## Result

| | Votes |
|---|---|
| API votes 2015–2026 | 10 360 |
| avoindata votes in the database | 10 277 |
| matched on the natural key | 10 275 |
| API only, held on or before 2026-10-07 | 13 |
| API only, held after the snapshot (2026-10-08 → 2026-11-25) | 72 |
| avoindata only | 2 |

**MP rows.** 10 273 matched votes had avoindata MP rows, 2 044 319 MP rows in all. In 10 271 of
these votes, every MP's `person_id` and choice are the same in both sources. The 2 others:

| Vote | avoindata `vote_id` | Difference |
|---|---|---|
| 2023-60-1 | 51161 | person_id 1334: avoindata `Poissa`, API `Jaa`; totals jaa 153→154, poissa 27→26 |
| 2023-60-2 | 51163 | same person, same change; jaa 96→97, poissa 27→26 |

Both sources are internally consistent: each one's MP rows add up to its own totals. The minutes
do not state these two votes in the parsed sentence form (`not_in_minutes_or_ambiguous`), so no
third source decides between them. **Treat that MP's choice in these two votes as unknown.** The
database keeps the avoindata rows.

**Totals differ in 5 votes.** Two of them are the votes above. The other 3 are 2022-45-1…3
(`vote_id` 49119, 49121, 49123). The README already explains these as a vacant seat: avoindata
counted the empty seat as `Poissa` (total 199), while the API has total 198, matching the 198 MP
rows. The API agrees with the MP rows here.

**Annulled flag differs in 5 votes.** In 4 of them the API says annulled and avoindata does not:

- 2018-176-10: 84–51–0–64, "33.60.31, mietintö / 11";
- 2019-13-1: 0–0–0–199;
- 2019-80-1: Swedish-only in avoindata, 0–0–0–199. The eduskunta.fi search already marked it
  annulled;
- 2021-1-1: 1–0–0–198.

In the fifth, 2025-104-2 (30–1–0–168), the API says not annulled and avoindata says annulled. The
database keeps the avoindata flag, which `person` uses to exclude votes. Treat these 5 as
disputed.

**API only, on or before the snapshot (13).**
- 12 are annulled votes with 199 MP rows each: 2015-84-27, 2018-1-1, 2019-1-1, 2020-125-1,
  2020-143-2, 2021-118-1, 2021-118-2, 2022-1-1, 2022-81-44, 2023-62-16, 2023-67-1 and 2024-47-1.
  Eight of them are the annulled `vote_number` gaps in the README.
- **2024-125-4 is a real, not-annulled roll call** (119–53–0–27, "Liitteen verotaulukko 1,
  mietintö / Joona Räsänen"). avoindata lacked it, and its 199 MP rows are now loaded. The
  minutes give its direction.
- 2025-130-1, the README's other missing roll call, is missing from the new API too (404).

**avoindata only (2):** 2026-60-3 (`vote_id` 56580) and 2026-63-17 (56666), both regular votes
from June 2026. The new API returns 404 for both. They stay in the database from avoindata, and
the backup is now their only source.

**MP rows filled for the 2 Swedish-only votes.** 2019-80-1 (43904) and 2023-73-21 (51454) had no
Finnish row in avoindata and no MP rows here. Their MP rows (199 each) now come from the API, with
`mp_vote_loads.source = 'api'` and `check_note = 'mp_rows_from_api'`.

**Other fields.**
- Titles differ in 14 votes. Most differences are whitespace or a name spelling (e.g. "Veijo" →
  "Veikko Vallin", "PInja" → "Pinja"), and in 2025 a few wordings changed ("Lakiehdotuksen" →
  "Lakiehdotusten", "(vl 29)" → "(vl 2)").
- One title is reversed. The README calls 2021-114-1 (`vote_id` 47449) the one title whose order
  contradicts the minutes. The API's title, "Aki Lindeń / Mika Niikko", now agrees with them.
- Matters differ in 2 votes, the Swedish-only ones (Swedish vs Finnish identifier).
- `started_at`: avoindata's naive timestamps are UTC in 7 737 votes and local time in 2 531. In 7,
  neither matches the API's start time. The API gives local time with its offset. New rows store
  it verbatim.
- Group codes differ on 2 540 MP rows. Most are a missing group code in the API where avoindata
  had one: `at` (986 votes), `kp` (148), `uv` (33 + 32), `AT` (7). A few are renamed codes: `si→sin`,
  `kesk→erk`, `erk→tv`, `kok→HH` and `eruo→kok`. `person`'s party line uses avoindata's codes,
  which the database keeps.

## What is stored now

- The 10 disputed votes are marked in the database, not only here. Each has
  `mp_vote_loads.check_note` with `api_differs: …`: 5 annulled flags, 3 vacant-seat totals and the
  2 MP disputes. The avoindata values themselves are unchanged.

- avoindata votes keep `vote_id` = `AanestysId` and all their columns. `vote_key` and
  `vote_tallies` are added from the API.
- The 85 API-only votes get `vote_id = year·10⁶ + session·10³ + number` and `source = 'api'`, with
  the API's MP rows. Every one's MP rows add up to its totals. The 72 new votes run through
  2026-11-25, the latest vote the API had on 2026-11-26.
- Directions for the new sessions come from the minutes in avoindata `VaskiData`, which is still
  served: 70 of the 73 non-annulled API-only votes are labelled. That run also labelled the
  5 votes of PTK 94/2026 vp, which the 2026-10-08 minutes text did not state.
