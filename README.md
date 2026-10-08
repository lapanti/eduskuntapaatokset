# eduskuntapaatokset

Fetch and analyze what Finnish MPs **actually did** in the eduskunta: roll-call votes per MP, the
documents those votes were about, and signed initiatives — from the parliament's open data API,
into a local SQLite database that joins onto `an external dataset` (what they *said*) by person.

Sibling of `a sibling repository` (municipal and wellbeing-county decisions from Dynasty portals). Same
analytical rules, same fact-first register, same join key: a person resolved through the vaalit.fi
candidate files.

## Source

`https://avoindata.eduskunta.fi/api/v1` — public, no auth, JSON. Row-oriented tables; every table is
read with `tables/<Table>/rows?perPage=N&page=M` (or `pkStartValue=<id>` to resume by primary key)
and filtered with `columnName=<col>&columnValue=<val>`. Tables that matter (see
`docs/handoff-2026-10.md` for columns and samples):

| Table | What | Rows |
|---|---|---|
| `SaliDBAanestys` | one row per plenary roll-call vote: session date, vote title, agenda item, totals, protocol URL, valtiopäiväasia | ~1996→ |
| `SaliDBAanestysEdustaja` | one row per MP per vote: name, `EdustajaHenkiloNumero`, group abbreviation, Jaa/Ei/Tyhjää/Poissa | 27k+ per delta |
| `SaliDBAanestysJakauma` | per-vote tallies per parliamentary group | |
| `SaliDBAanestysAsiakirja` | vote → documents (HE, VM, LA, …) with URLs | |
| `MemberOfParliament` | MPs with `personId` (= `EdustajaHenkiloNumero`), party, biography XML incl. vaalipiiri | 2705 |
| `VaskiData` | the documents themselves as XML (bills, initiatives, written questions, committee reports) | 345k |
| `SaliDBPuheenvuoro` | plenary speeches | |

## Status

Steps 1–3 of `docs/handoff-2026-10.md` are done: MPs, plenary roll-call votes from 2015 on with
what Jaa and Ei meant per vote, and each MP's choice and the documents per vote. Initiatives and
the join to `an external dataset` are not built yet.

```bash
.venv/bin/eduskunta load members      # MemberOfParliament, 27 requests
.venv/bin/eduskunta load votes        # SaliDBAanestys 2015→, ~210 requests; --from-year/--to-year
.venv/bin/eduskunta load directions   # session minutes, 1 request per session (~495)
.venv/bin/eduskunta load mp-votes     # 3–12 requests per vote (budget votes), ~12 h; resumable
.venv/bin/eduskunta report mp-votes   # offline: coverage and every per-vote check that failed
.venv/bin/eduskunta person --person-id 1306 --json   # offline, read-only: one MP's record
# every load: --refresh bypasses the cache, --db relocates the database
```

**Offset paging is unreliable.** `pkStartValue` and `sortColumn` are ignored, and pages of a
filtered table come back in no stable order: each request returns a random selection, so page 0
and page 1 repeat some rows and miss others (vote 56880: 119 to 199 unique of its 199 rows per
fetch, observed 2026-10-07). `load mp-votes` compensates by refetching (below). `load votes` and
`load members` page the same way and do not; see `votes` caveats.

### `votes`

One row per plenary roll-call vote (`vote_id` = `AanestysId`). Each vote exists once per language
with different ids; the Finnish row is kept, and the Swedish one only when no Finnish row exists
(2 votes). `session_date` comes from the vote's local start time, because `IstuntoPvm` is
UTC-shifted on recent rows (7735 of 10270 differ). Annulled votes are kept with `annulled = 1`.
Relative paths become `https://www.eduskunta.fi/…` URLs (`minutes_url`, `matter_url`, `result_url`).

**Direction.** Titles before 2025 read "A / B" and do not say which side is Jaa. The labels come
from the session minutes instead, which state every roll call as
`Pia Viitasen ehdotus 3 "jaa", Peter Östmanin ehdotus 2 "ei". Äänestyksen tulos: jaa 168, ei 20;
poissa 11 (äänestys 3).` That sentence is stored in `evidence` as the minutes text with XML markup
stripped and whitespace collapsed (so a stray space can sit before a comma); the source document is
`minutes_url`, and `direction_source = 'minutes'`. A match counts only when its tally equals the
vote's own totals. Titles that spell out "… JAA / … EI" (2025 on) are parsed into
`title_jaa_label`/`title_ei_label` as a cross-check; a disagreement would null the labels.
Nothing is inferred from title order or party line.

Coverage of the 2026-10-06 load, 10272 votes:

| Year | Votes | Labelled | Not found in minutes | Tally mismatch |
|---|---|---|---|---|
| 2015 | 528 | 525 | 3 | 0 |
| 2016 | 842 | 838 | 4 | 0 |
| 2017 | 1113 | 1112 | 1 | 0 |
| 2018 | 1354 | 1350 | 4 | 0 |
| 2019 | 644 | 633 | 8 | 3 |
| 2020 | 863 | 855 | 8 | 0 |
| 2021 | 1110 | 1108 | 2 | 0 |
| 2022 | 1029 | 1028 | 1 | 0 |
| 2023 | 894 | 890 | 4 | 0 |
| 2024 | 1181 | 1177 | 4 | 0 |
| 2025 | 487 | 479 | 8 | 0 |
| 2026 | 227 | 225 | 2 | 0 |

- **Cross-check:** all 582 votes with an explicit JAA/EI title agree with the minutes; none disagree.
- **Title order is not evidence.** As a parser diagnostic only (not stored), the "A / B" titles
  before 2025 were compared with the minutes labels: 8024 agree with "A = Jaa", 284 cannot be
  compared, and 1 is reversed. Vote 47449 is titled "Pöydällepanon ajankohta, Mika Niikko / Aki
  Lindeń", but its minutes (PTK 114/2021 vp) put Lindén's proposal on Jaa, with a matching tally.
- **Unlabelled (`jaa_label IS NULL`, 52 votes):** `direction_note` says why. The 49
  `not_in_minutes_or_ambiguous` are 14 annulled votes, the 2 Swedish-only votes (minutes in
  Swedish), and 33 votes stated in other sentence shapes (e.g. prime-minister election, urgency
  votes "julistaminen kiireelliseksi"). The 3 `tally_mismatch` votes (43875, 43877, 43879) have minutes stating one more absent
  MP than the vote row. Treat all 52 as direction unknown.
- **`label_untrimmed` (14 votes):** a speaker heading or motion text ran into the label. The
  direction is sound; read `evidence` for the wording.
- **Labels are the minutes' wording**, often "Mietintö" vs "X:n ehdotus N". Which side is the
  committee, the government or the opposition is a later, per-vote reading of `evidence`.

- **`votes` may be short.** In 9 sessions `vote_number` has gaps (10 numbers). Two of them are
  roll calls stated in the minutes: PTK 125/2024 vp vote 4 and PTK 130/2025 vp vote 1. They are
  most likely lost to the unstable paging above; the other 8 are not in the parsed minutes and
  are unverified. Not fixed yet.
  ```sql
  SELECT session_year, session_number, count(*), max(vote_number) FROM votes
  GROUP BY 1, 2 HAVING count(*) != max(vote_number);
  ```

```sql
SELECT vote_id, session_date, title, jaa_label, ei_label, evidence, minutes_url
FROM votes WHERE matter = 'HE 9/2015 vp';
```

### `mp_votes`, `vote_documents`

| Table | One row per | From |
|---|---|---|
| `mp_votes` | MP per vote (`row_id` = `EdustajaId`): `person_id`, `group_code`, `choice` | `SaliDBAanestysEdustaja` |
| `vote_documents` | document per vote (`row_id` = `AsiakirjaId`): e.g. `VaVM 1/2015` + URL | `SaliDBAanestysAsiakirja` |
| `mp_vote_loads` | vote crawled: row counts, `fetch_attempts`, `counts_match`, `check_note` | the checks below |

Only Finnish votes are crawled (`language = 'fi'`); MP rows exist under both language ids, and the
2 Swedish-only votes have none here. `person_id` is `EdustajaHenkiloNumero`; first and last name
are kept as given for auditing only. `choice` is `EdustajaAanestys` verbatim (`Jaa`, `Ei`,
`Tyhjää`, `Poissa`); nothing is imputed. `group_code` is the raw abbreviation (`sd`, `kok`, `r`).

**Fetching.** Because of the unstable paging, each vote's MP rows are refetched and merged by
`EdustajaId` until there are `votes.total` of them, two draws in a row add nothing, or 8 draws are
made. `fetch_attempts` records how many. The API sits behind CloudFront, which caches each URL, so
asking for the same pages again returns the same bad draw (vote 36441: 127 of 199 unique four
times running); draw n therefore uses `perPage = 101 − n`, a new URL. The local cache holds only
the last draw, so the database row, not the cache, is the record of a vote.

Budget votes link every budget motion: a 2015 talousarvio vote has 364 documents (TAA 1–364/2015
and the VaVM). Lists over one page get one extra draw; there is no total to check them against.

**Checks** (`mp_vote_loads`, listed by `report mp-votes`):
- `counts_match = 1` when the per-MP Jaa/Ei/Tyhjää/Poissa counts equal the vote's
  `jaa/ei/tyhjia/poissa`. Since the fetch stops at `votes.total` rows, this verifies the split,
  not completeness by itself; a shortfall shows as a mismatch.
- `check_note` lists every deviation: each differing bucket, choices outside the four, rows
  without `person_id`, a person or document listed twice, rows of another vote, a row whose
  content changed between draws.
- `person_id`s missing from `members` are not rejected (no foreign key) but reported.
- A vote that fails after the client's retries is left unmarked and retried on the next run.

Coverage of the 2026-10-07 load: all 10270 Finnish votes, 2043722 MP rows (373 distinct
`person_id`s, all in `members`, none missing), 2930304 document rows. No vote failed.

| Year | Votes | MP rows | Refetched | Count mismatch | No documents |
|---|---|---|---|---|---|
| 2015 | 528 | 105072 | 24 | 0 | 20 |
| 2016 | 842 | 167558 | 37 | 0 | 9 |
| 2017 | 1113 | 221487 | 39 | 0 | 11 |
| 2018 | 1354 | 269446 | 75 | 0 | 13 |
| 2019 | 643 | 127954 | 26 | 0 | 17 |
| 2020 | 863 | 171737 | 21 | 0 | 2 |
| 2021 | 1110 | 220890 | 26 | 0 | 14 |
| 2022 | 1029 | 204766 | 21 | 3 | 11 |
| 2023 | 893 | 177707 | 20 | 0 | 14 |
| 2024 | 1181 | 235019 | 25 | 0 | 30 |
| 2025 | 487 | 96913 | 17 | 0 | 17 |
| 2026 | 227 | 45173 | 67 | 0 | 26 |

- **The 3 mismatches are a vacant seat, not missing data.** Votes 49119, 49121 and 49123
  (PTK 45/2022 vp, 2022-04-27) each have one Poissa more in the vote totals than in the MP rows.
  No MP held the seat that day: Ilkka Kanerva's (kok, person_id 170) term ended 2022-04-14 (last
  vote 2022-04-06), and Ville Valkonen (kok, 1483), present in later votes, started 2022-04-29
  (`member_terms`). The totals count the empty seat as absent; the MP rows have no one there.
  Nothing is imputed.
- **Refetching left 20 votes short on the first pass** (two fruitless draws in a row); reloading
  them with `--vote-id` completed 17. `fetch_attempts` is from the last load.
- **Documents:** 6580 votes have more than one page of documents, all on 11 budget matters;
  within each matter every vote has the same count, which is the only completeness check there is.
  184 votes have no document rows.
- `check_note = 'documents_paged'` alone is bookkeeping, not an anomaly; no vote has any other
  note.

```sql
-- how one MP voted, with what Jaa and Ei meant and the source
SELECT v.session_date, v.matter, m.choice, v.jaa_label, v.ei_label, v.minutes_url
FROM mp_votes m JOIN votes v USING (vote_id) WHERE m.person_id = 1306 ORDER BY v.started_at;
```

### `members` tables

| Table | One row per | From |
|---|---|---|
| `members` | MP (`person_id` = `personId` = `EdustajaHenkiloNumero`) | `XmlDataFi` + API columns |
| `member_terms` | term served (`Edustajatoimi`) | XML |
| `member_districts` | vaalipiiri period, `is_current` for `NykyinenVaalipiiri` | XML |
| `member_groups` | group membership span, `is_current` for `NykyinenEduskuntaryhma` | XML |
| `member_minister_posts` | ministerial post with cabinet | XML |

Dates are ISO text. `birth_year` and some death dates are year-only in the source. Group codes stay
raw (`r01`, `sd01`); mapping them to vaalit.fi party labels belongs to the join step.

Caveats observed in the 2026-10-06 load: 2677 MPs. The source of the 2705 in the table above is
unknown; `tables/counts` gives import deltas, not totals. Every member's primary source is its
`members.source_url`, i.e.
`https://avoindata.eduskunta.fi/api/v1/tables/MemberOfParliament/rows?columnName=personId&columnValue=<person_id>`.

- **"Current" fields are not proof of a sitting MP.** 210 MPs have a current district but only 200
  a current group. The other 10 (person_id 926, 941, 963, 1310, 1340, 1387, 1400, 1451, 1487, 1494)
  have an open term and current district but no current group; the reason is not in this table.
  Decide "sitting on date D" from `member_terms`, `member_groups` and, once loaded, actual votes.
  ```sql
  SELECT person_id FROM members WHERE current_district_code IS NOT NULL AND current_group_code IS NULL;
  ```
- **`minister` is the API's flag, not the XML.** It marks 12 MPs, while 19 have an open-ended
  `member_minister_posts` row. Example: person_id 1306 has flag 0 and an opetusministeri post from
  2024-07-05 with no end date. Neither source is authoritative alone; check the valtioneuvosto
  record before claiming someone is or was minister on a date.
  ```sql
  SELECT p.person_id, m.minister, p.title, p.start_date FROM member_minister_posts p
  JOIN members m USING (person_id) WHERE p.end_date IS NULL;
  ```
- **`party`** is the API's English group name, filled for current MPs only (200 rows).
- **`person_type`** (`tyyppiKoodi`) is missing for 131 records, including person_id 109 whose XML
  has terms as an MP; do not filter on it.

### `person`

```bash
.venv/bin/eduskunta person --person-id 1306 --json   # or --name "Anders Adlercreutz"; --since 2023-04-05
```

One MP's record, offline and read-only through its own `mode=ro` connection (`db.connect` writes
the schema): `member` with terms, groups and minister posts, `totals`, `absence_rate`,
`party_line`, `deviations[]` (labels, `evidence`, `minutes_url`, `result_url`) and `dq[]`. `_meta`
holds the definitions and what a caller must do before claiming anything. A name or id with
neither a member nor votes gives `member: null` and exit 0; a name that matches several members
exits 2 and lists them.

- **Counted votes** leave out annulled votes and votes whose MP rows do not add up to their totals
  (`counts_match = 0`). `excluded` counts both; `dq` lists each mismatch with his choice.
- **Party line:** the plurality of Jaa/Ei/Tyhjää among the present members of his group in that
  vote, him included, i.e. the per-group tally on the result page. No other member present, or a
  tie, gives no line; `erk` (non-attached) is no group. His group is the vote's own
  `mp_votes.group_code`. `member_groups` codes do not map onto it for the small groups (`uv01` is
  `uv`, `si` and `sin`; `pg60` is `erk`; `pg61` is `tv`; `kp02` is `kp` and `tl`; `at01`/`at02`
  are `AT`, `at` and `vkk`), so they only name it.
- **`group_median_rate`:** the same rate for every MP of his group over the votes in which he sat
  in it, MPs with at least 100 lines.
- **Absence is not split by ministerial period** yet; a minister's `absence_rate` includes it.

Check of 2026-10-08, Anders Adlercreutz (1306): 10252 counted votes, Jaa 6950, Ei 1845, Tyhjää 38,
Poissa 1419 (absence 13.8 %), after 15 annulled votes and the 3 vacant-seat mismatches above (Jaa
in each). Party line r: 143 deviations in 8811 votes with a line (1.62 %), 22 ties; group median
0.85 % over 17 MPs. A line taken without him would count 165 in 8818: every member of an evenly
split group becomes a deviator, so the line includes him.

## Analytical honesty

A "Jaa" in the eduskunta is not "in favour" either: the chair's äänestysesitys fixes what Jaa and Ei
mean for that vote (typically the committee's proposal vs a counter-proposal or a rejection
motion). Directional claims need the vote's own proposal text (`AanestysOtsikko` is often enough —
"Hylkäysehdotus Lastikka/Koskela" — but verify against the protocol URL). Never impute a vote from
party line; `Poissa` is absent, not opposed. Every claim carries its primary-source URL.

## Layout

```
eduskuntapaatokset/   package: api.py (client), db.py (schema), members.py, votes.py, minutes.py,
                      mp_votes.py, person.py (read-only per-MP record)
config/               taxonomy maps (eduskunta groups → vaalit.fi party labels; topics)
data/                 SQLite + raw cache (gitignored; personal data, never commit)
docs/                 handoff and recon notes
tests/
```
