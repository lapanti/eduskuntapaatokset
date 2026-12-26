# eduskuntapaatokset

Fetch and analyze what Finnish MPs **actually did** in the eduskunta: roll-call votes per MP, the
documents those votes were about, plenary speeches and written questions — from the parliament's
open data API, into a local SQLite database keyed by person.

The identity key is the eduskunta's own person number (`members.person_id` =
`EdustajaHenkiloNumero` = `MemberOfParliament.personId`), never a matched name. Anything else keyed
by the same number, or by a vaalit.fi candidacy matched to it, can join onto this database.

## Source

**Since 2026-11-26: `https://api.eduskunta.fi/api/v1`** (OpenAPI at
`https://api.eduskunta.fi/openapi.json`). Public, no auth, JSON, 180 GET and 90 POST requests a
minute per IP. The old API below is being emptied: on 2026-11-26 `SaliDBAanestys` had 166 rows.
`eduskunta_api.EduskuntaApi` reads bulk data through `POST search/dataset` jobs (NDJSON via a
signed S3 URL, no 10 000 cap). It checks each job against `POST search/count` and for duplicate
ids, and filters only with exact `stringValue` (`match` is fuzzy). It reads single votes with
`GET taysistunnot/aanestykset/<year>-<session>-<number>`.

| Category / endpoint | What | Stored in |
|---|---|---|
| `aanestys` by `istuntovpvuosi` | roll-call votes with per-MP choices and tallies by group, government/opposition and district; 15 659 votes 2008→ | `votes`, `mp_votes`, `vote_tallies` |
| `puheenvuoro` by `valtiopaivavuosi` | plenary speeches with full text; 282 515 in all, from 1999 | `speeches`, `group_speeches` |
| `valtiopaivaasia`, `asiakirjatyyppikoodi = KK` | written questions; 41 907 | `written_questions` |
| `kansanedustaja`, all | MPs; 2 677 | `members` + child tables |
| `asiakirja` by `valtiopaivavuosi`, `asiakirjatyyppikoodi = PTK` | session minutes (`fullText`), for directions | `votes.jaa_label` … |
| `GET asiakirjat/edktunnus/{id}/xml` | a document's raw XML, where the index has no `fullText` | (directions) |

Nothing is read from the old API any more except by the `avoindata-*` commands. Members and
directions moved on 2026-11-26; reconciliation in
`docs/reconciliation-members-directions-2026-11.md` and under "Members and directions on the new
API" below. `GET asiakirjat/eduskuntatunnus/PTK n/yyyy vp` is not used: for PTK 94/2026 vp it
returned 10 of the session's 20 documents one day and none the next.

### Old API (avoindata)

`https://avoindata.eduskunta.fi/api/v1` — public, no auth, JSON. Row-oriented tables; every table is
read with `tables/<Table>/rows?perPage=N&page=M` (or `pkStartValue=<id>` to resume by primary key)
and filtered with `columnName=<col>&columnValue=<val>`. Tables that matter:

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

Built: MPs, plenary roll-call votes from 2015 on with
what Jaa and Ei meant per vote, and each MP's choice and the documents per vote. Since 2026-11-26
votes come from api.eduskunta.fi, reconciled against the 2026-10-08 avoindata snapshot
(`docs/reconciliation-2026-11.md`). Plenary speeches, group speeches and written questions are
loaded from 2015 on. Initiatives are not built yet.

```bash
.venv/bin/eduskunta load members        # api.eduskunta.fi kansanedustaja, 1 dataset job
.venv/bin/eduskunta load votes          # api.eduskunta.fi, 1 dataset job per year 2015→ (~12 jobs)
.venv/bin/eduskunta load directions     # session minutes, 1 asiakirja dataset job per year
                                        #   (+ raw XML where needed); --minutes-id "PTK n/yyyy vp"
.venv/bin/eduskunta load speeches       # api.eduskunta.fi, 1 dataset job per year 2015→
.venv/bin/eduskunta load group-speeches # the same, type R only
.venv/bin/eduskunta load questions      # api.eduskunta.fi KK, 1 dataset job per year 2015→
.venv/bin/eduskunta report reconcile    # avoindata rows vs api.eduskunta.fi (cached datasets)
.venv/bin/eduskunta report mp-votes     # offline: coverage and every per-vote check that failed
.venv/bin/eduskunta report speeches     # offline: by type and year, speakers not in members
.venv/bin/eduskunta report questions    # offline: by year, askers not in members
.venv/bin/eduskunta person --person-id <id> --json    # offline, read-only: one MP's record
.venv/bin/eduskunta search asumistu --since 2026-01-01 --group sd    # offline, read-only: by topic, date, group
# loads from api.eduskunta.fi: --from-year/--to-year; the current year is always refetched,
# past years come from the cache; every load: --refresh refetches every year,
# --db relocates the database; the top-level --cache-dir relocates the cache
# old API, kept to document the snapshot: load avoindata-votes, load avoindata-mp-votes
```

The maintainer keeps a local, read-only backup of the last avoindata state
(`data/backup/eduskunta-2026-10-08.db`, not distributed). It is the only copy of what the old API returned: 2 of its votes are not in the new API.

## Schema

Join key everywhere: `person_id` = `members.person_id` = avoindata `EdustajaHenkiloNumero` =
api.eduskunta.fi `henkilonumero`/`henkilonro`. The two are the same number space: all 199 MPs of
vote 2026-94-5 are in `members`, with identical choices and group codes in both APIs. 373
`person_id`s in `mp_votes` and 373 in `speeches`; all are in `members`.

| Table | One row per | Key | Rows 2026-11-26 |
|---|---|---|---|
| `members` (+ `member_terms`, `_districts`, `_groups`, `_minister_posts`) | MP | `person_id` | 2 677 |
| `votes` | plenary roll call 2015→ | `vote_id`; natural key (`session_year`, `session_number`, `vote_number`) = `vote_key` | 10 362 |
| `mp_votes` | MP per vote | (`vote_id`, `person_id`) | 2 062 030 |
| `mp_vote_loads` | vote whose MP rows are stored, with count check | `vote_id` | 10 362 |
| `vote_documents` | document per vote (avoindata only) | `row_id` | 2 930 307 |
| `vote_tallies` | group / government-opposition / district tally per vote | (`vote_id`, `kind`, `position`) | 254 883 |
| `speeches` | plenary speech 2015→ | `speech_id` | 137 306 |
| `group_speeches` (view) | `speeches` with `type_code = 'R'` | `speech_id` | 2 041 |
| `written_questions` | KK 2015→ | `question_id` | 7 387 |

The full column reference is in the comments in `eduskuntapaatokset/db.py`. The vote tables'
columns:

| Table | Column | Meaning |
|---|---|---|
| `votes` | `vote_id` | avoindata `AanestysId`, or `year·10⁶ + session·10³ + number` for API-only votes |
| | `vote_key` | the API's id, `"<year>-<session>-<number>"` |
| | `source` | `avoindata` or `api`: where the row's columns came from |
| | `session_year`, `session_number`, `vote_number` | natural key, unique |
| | `session_date`, `started_at` | local date; the start time as the source gave it (see the reconciliation for UTC vs local) |
| | `annulled` | 1 = annulled vote, to be excluded from any count |
| | `title`, `item_title`, `item_stage` | vote title (äänestysotsikko), agenda item, processing stage |
| | `matter`, `matter_url` | main matter, e.g. `HE 132/2026 vp`, and its eduskunta.fi page |
| | `minutes_id`, `minutes_url`, `result_url` | session minutes `PTK n/yyyy vp` and the vote's result page |
| | `jaa`, `ei`, `tyhjia`, `poissa`, `total` | the vote's totals |
| | `jaa_label`, `ei_label` | what Jaa and Ei meant, from the minutes; NULL = unknown |
| | `direction_source`, `evidence`, `direction_note` | `minutes`, the verbatim sentence, or why the labels are NULL |
| | `title_jaa_label`, `title_ei_label` | labels parsed from "… JAA / … EI" titles (2025→), a cross-check only |
| | `source_url`, `loaded_at` | primary-source URL of the row; load time (UTC) |
| `mp_votes` | `vote_id`, `person_id` | the vote and the MP (henkilönumero) |
| | `choice` | `Jaa`, `Ei`, `Tyhjää` or `Poissa`, verbatim; nothing imputed |
| | `group_code` | the MP's parliamentary group in that vote, raw (`sd`, `kok`, `vihr` …); may be NULL |
| | `first_name`, `last_name` | as given, for auditing only |
| | `row_id` | avoindata `EdustajaId`, or a local id |
| `mp_vote_loads` | `vote_id` | the vote whose MP rows are stored |
| | `counts_match` | 1 = the MP rows add up to the vote's totals |
| | `check_note` | every deviation, including `api_differs: …` for disputed values |
| | `source` | `avoindata` or `api`: where the MP rows came from |
| `vote_tallies` | `vote_id`, `kind`, `position` | key; `kind` is `group`, `government` or `district` |
| | `name` | the group, "Hallitusryhmät"/"Oppositioryhmät", or the district |
| | `jaa`, `ei`, `tyhjia`, `poissa`, `total` | the tally, as the API gives it |

**Offset paging is unreliable.** `pkStartValue` and `sortColumn` are ignored, and pages of a
filtered table can come back in no stable order: each request returns a random selection, so
page 0 and page 1 repeat some rows and miss others (vote 56880: 119 to 199 unique of its 199 rows
per fetch, observed 2026-10-07). Every paged load therefore goes through
`api.Client.complete_rows`: the whole result is drawn repeatedly, draw n with `perPage = 101 − n`
(a new URL, past CloudFront's per-URL cache), merged by primary key, until a target count is
reached (MP rows: the vote's total), two draws in a row add nothing, or 30 draws (reported as not
converged). A result that fits on one page is taken whole. A draw CloudFront served from its cache
(`x-cache: Hit`) is not counted as fruitless; none occurred in the 2026-10-08 reload. A row that
differs between draws is counted as a conflict and its latest version kept, since draw 1 may come
from the local cache.

`SaliDBAanestys` by year and `MemberOfParliament` turned out stable: on the 2026-10-08 reload,
draws 2 and 3 added no row to any year or to the members, so the single-pass loads before it had
lost nothing. The instability is observed on `SaliDBAanestysEdustaja`; `SaliDBAanestysAsiakirja`
lists over one page are drawn twice as a precaution.

### `votes` from api.eduskunta.fi (2026-11-26 →)

`load votes` stores every vote of each year's dataset by these rules (`api_votes.py`):

- **A vote already stored from avoindata** (`source = 'avoindata'`) keeps its `vote_id`
  (`AanestysId`), its columns and its MP rows. It gains `vote_key` and its `vote_tallies`.
  Differences are reported by `report reconcile`, not written over. The only exception: where
  avoindata gave no MP rows (the 2 Swedish-only votes), the API's are stored with
  `mp_vote_loads.source = 'api'`.
- **A vote only the API has** gets `vote_id = year·10⁶ + session·10³ + number` (2026-94-5 would be
  `2026094005`), far above any `AanestysId`, with `source = 'api'`. Its `mp_votes.row_id` is
  local, because the API has no row id. `started_at` is the API's local time with offset, and
  `session_date` is its date. `minutes_url`, `matter_url` and `result_url` are built in the same
  `https://www.eduskunta.fi/…` form as before. There are no `vote_documents` rows: the API's
  `kohta.asiakirjat.eduskuntatunnukset` was empty in all 10 360 votes. The main document is
  `matter`.
- `choice` is `kayttaytyminen.fi` verbatim (`Jaa`, `Ei`, `Tyhjää`, `Poissa`; no other value
  occurs). `group_code` is `edkryhmalyhenne.fi`, missing on 2 338 MP rows. The counts are checked
  as for avoindata, and all 87 API-sourced votes add up.
- Directions come from the minutes as before (`load directions --minutes-id …`).

Coverage on 2026-11-26: 10 362 votes, 10 277 from avoindata and 85 from the API. The 85 are 72
held 2026-10-08 → 2026-11-25 and 13 that avoindata never had (12 annulled, and the real roll call
PTK 125/2024 vp vote 4). Of the 73 that are not annulled, 70 are labelled from the minutes.
Reconciliation of the snapshot: `docs/reconciliation-2026-11.md`. In short:

- 10 271 of 10 273 votes are identical MP by MP. In the other 2 (2023-60-1/2), one MP is `Poissa`
  in avoindata and `Jaa` in the API: unknown.
- 5 annulled flags and 3 vacant-seat totals differ.
- 2 avoindata votes (2026-60-3, 2026-63-17) are not in the new API.

**Disputes are flagged in the database.** Every avoindata vote that disagrees with the API gets
`api_differs: …` appended to `mp_vote_loads.check_note`. The note covers annulled, totals and
each MP whose choice differs (e.g. `person 1334 Poissa→Jaa`); the avoindata values stay as
stored. 10 votes are flagged: 5 annulled, 3 vacant-seat totals and the 2 MP disputes. `report
mp-votes` lists them. `person`'s `dq` lists only votes whose counts do not add up, so it shows the
vacant-seat ones but not the others. Check `check_note` before claiming a choice in a flagged vote.
```sql
SELECT v.vote_key, l.check_note FROM mp_vote_loads l JOIN votes v USING (vote_id)
WHERE l.check_note LIKE '%api_differs%';
```

**`vote_tallies`**: the API's per-vote tallies by parliamentary group (`kind = 'group'`, the full
group name), government vs opposition (`'government'`: "Hallitusryhmät"/"Oppositioryhmät") and
electoral district (`'district'`). They are stored for every vote the API has, avoindata ones
included. They are the API's own aggregation, not recomputed. The group name is not unique per
vote: 164 votes of 2018–19 list "Sininen eduskuntaryhmä" twice with different tallies, so the key
includes `position`. Which MPs counted as government in a given vote is the API's reading, and
whatever relies on it should say so.

### `votes`

One row per plenary roll-call vote (`vote_id` = `AanestysId`). Each vote exists once per language
with different ids; the Finnish row is kept, and the Swedish one only when no Finnish row exists
(2 votes, below). Each year's rows of both languages are merged over all draws before a language
is picked. `session_date` comes from the vote's local start time, because `IstuntoPvm` is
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

Coverage of the 2026-10-08 load, 10277 votes (the 2026-10-06 load plus the 5 votes of
PTK 94/2026 vp, held 2026-10-07; no other vote added, removed or changed):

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
| 2026 | 232 | 225 | 7 | 0 |

- **Cross-check:** all 582 votes with an explicit JAA/EI title agree with the minutes; none disagree.
- **Title order is not evidence.** As a parser diagnostic only (not stored), the "A / B" titles
  before 2025 were compared with the minutes labels: 8024 agree with "A = Jaa", 284 cannot be
  compared, and 1 is reversed. Vote 47449 is titled "Pöydällepanon ajankohta, Mika Niikko / Aki
  Lindeń", but its minutes (PTK 114/2021 vp) put Lindén's proposal on Jaa, with a matching tally.
- **Unlabelled (`jaa_label IS NULL`, 67 votes on 2026-11-26):** `direction_note` says why. 26
  are annulled votes and 36 are stated in sentence shapes the parser does not read (e.g.
  prime-minister election, urgency votes "julistaminen kiireelliseksi"), all
  `not_in_minutes_or_ambiguous`. The 2 Swedish-only votes (`PR 73/2023 rd`, `PR 80/2019 rd`) are
  `minutes_missing` from the api.eduskunta.fi loader (no Finnish minutes id to look up; they were
  `not_in_minutes_or_ambiguous` before). The 3 `tally_mismatch` votes (43875, 43877, 43879) have
  minutes stating one more absent MP than the vote row. Treat all 67 as direction unknown.
- **`label_untrimmed` (14 votes):** a speaker heading or motion text ran into the label. The
  direction is sound; read `evidence` for the wording.
- **Labels are the minutes' wording**, often "Mietintö" vs "X:n ehdotus N". Which side is the
  committee, the government or the opposition is a later, per-vote reading of `evidence`.

- **`vote_number` gaps: 10 numbers in 9 sessions, none in avoindata.** They are not paging
  losses. Each was checked on 2026-10-08 against:
  - (a) `SaliDBAanestys` by year, over 3 draws;
  - (b) `SaliDBAanestys` filtered on `AanestysPoytakirja` (one session; Finnish rows only, one
    page except PTK 84/2015);
  - (c) the eduskunta.fi search, `POST https://www.eduskunta.fi/api/search` with
    `{"query": "<year>-<session>-<number>", "category": "aanestys"}`, an exact `id` match;
    positive control `2015-28-3`;
  - (d) the session minutes.

  For the two that are real roll calls, the unused `AanestysId`s between their neighbours also
  return no row in `SaliDBAanestys` or `SaliDBAanestysEdustaja`.

  | Session | # | (a), (b) avoindata | (c) eduskunta.fi search | (d) minutes |
  |---|---|---|---|---|
  | PTK 84/2015 vp | 27 | absent | annulled (`aanestysmitatoity`), 145–28–0–26 | not stated |
  | PTK 125/2020 vp | 1 | absent | annulled, 34–25–0–140 | not stated |
  | PTK 143/2020 vp | 2 | absent | annulled, 33–22–0–144 | not stated |
  | PTK 118/2021 vp | 1 | absent | annulled, 114–33–1–51 | not stated |
  | PTK 118/2021 vp | 2 | absent | annulled, 114–33–1–51 | not stated |
  | PTK 81/2022 vp | 44 | absent | annulled, 88–64–0–47 | not stated |
  | PTK 62/2023 vp | 16 | absent | annulled, 130–24–0–45 | not stated |
  | PTK 47/2024 vp | 1 | absent | annulled, 6–1–0–192 | not stated |
  | PTK 125/2024 vp | 4 | absent; ids 53327–53331 empty | **not annulled**, 119–53–0–27, "Liitteen verotaulukko 1, mietintö / Joona Räsänen" | stated |
  | PTK 130/2025 vp | 1 | absent; ids 55840–55844 empty | no match (hits for #10–19 of the session only) | stated |

  (Results are given as jaa–ei–tyhjiä–poissa.) Eight are annulled votes that avoindata leaves
  out; 15 other annulled votes are in it. **Two roll calls are missing from the source, with no MP
  rows:** PTK 125/2024 vp vote 4 and PTK 130/2025 vp vote 1. Their MPs' choices are unknown
  here; the search result for the first carries per-MP rows but no `AanestysId`, and nothing is
  loaded from it. Minutes:
  `https://www.eduskunta.fi/valtiopaivaasiakirjat/PTK+125/2024`,
  `https://www.eduskunta.fi/valtiopaivaasiakirjat/PTK+130/2025`.
  ```sql
  SELECT session_year, session_number, count(*), max(vote_number) FROM votes
  GROUP BY 1, 2 HAVING count(*) != max(vote_number);
  ```
  A missing *last* vote of a session leaves no gap and would not show here.
- **Swedish-only votes (2):** no Finnish row in any draw. 43904 (PR 80/2019 rd vote 1) has
  `annulled = 0` here, but the search marks it annulled with 0–0–0–199. 51454 (PR 73/2023 rd
  vote 21) is a real vote: the search has it, Finnish title included, not annulled,
  162–15–0–22. One vote has no Swedish twin: 55510 (PTK 69/2025 vp vote 16).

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

Coverage of the 2026-10-07 load plus the 5 votes added 2026-10-08: all 10275 Finnish votes,
2044717 MP rows (373 distinct `person_id`s, all in `members`, none missing), 2930307 document
rows. No vote failed.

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
| 2026 | 232 | 46168 | 72 | 0 | 28 |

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
  186 votes have no document rows.
- `check_note = 'documents_paged'` alone is bookkeeping, not an anomaly; no vote has any other
  note.

```sql
-- how one MP voted, with what Jaa and Ei meant and the source
SELECT v.session_date, v.matter, m.choice, v.jaa_label, v.ei_label, v.minutes_url
FROM mp_votes m JOIN votes v USING (vote_id) WHERE m.person_id = :person_id ORDER BY v.started_at;
```

### `speeches`, `group_speeches`

One row per plenary speech (`speech_id`, e.g. `PUH 114/2026/11/1/11`), from the API's
`puheenvuoro` category. The source is one dataset job per `valtiopaivavuosi`, excluding
`puheenvuoroXml`. `group_speeches` is a view of the ryhmäpuheenvuorot (`type_code = 'R'`), the
group's official position in a debate. `load group-speeches` fetches only those.

- **Speaker:** `person_id` = `puhuja.henkilonro`. Names are kept as given, for auditing only.
  `speaker_role` is `puhuja.asema` (a minister's title; NULL for MPs speaking as MPs).
  `speaker_group` is `puhuja.lisatieto` as given.
- **Text:** `puheenvuoro` verbatim, with interjections in `[brackets]`.
- **Times:** `started_at`/`ended_at` are UTC as given. `session_date` is the Europe/Helsinki date.
- **Sources:** `source_url` is a `GET /search?q=…` URL that returns exactly this speech;
  `minutes_url` is the session's minutes.

Coverage on 2026-11-26, 2015–2026: 137 306 speeches. Every year's dataset equals its count.

| Type | | Speeches |
|---|---|---|
| V | Vastauspuheenvuoro | 63 531 |
| T | Varsinainen puheenvuoro | 57 268 |
| N | Nopeatahtinen puheenvuoro | 5 823 |
| E | Esittelypuheenvuoro | 4 192 |
| R | Ryhmäpuheenvuoro | 2 041 |
| NULL | blank (`" "`) in the source | 4 451 |

- 78 speeches have no `henkilonro`. They are the oikeusasiamies, the oikeuskansleri and other
  officials, and are never matched by name.
- Every `person_id` is in `members`. 7 speeches have no text.
- The API also has 2 547 group speeches from 1999–2014, outside this window.

```sql
-- what a group said in a debate, next to how its MPs voted on the matter
SELECT s.session_date, s.speaker_group, s.first_name, s.last_name, s.matter, s.source_url
FROM group_speeches s WHERE s.matter = 'VK 7/2026 vp';
```

### `written_questions`

One row per kirjallinen kysymys (`question_id` = `KK 509/2026 vp`), from the API's
`valtiopaivaasia` category with `asiakirjatyyppikoodi = KK`, one dataset job per year.

- **Asker:** `person_id` is the first signer (`ensimmainenAllekirjoittaja`, always exactly 1).
- **Co-signers:** the source gives only a count (`other_signers`), not who they are. They are not
  attributed to anyone here, so a person's questions are the ones they asked first.
- **Answer:** `answer_id` and `answer_date` are the `KKV` in the processing documents.
  `answered_by` is the answering minister's person id.

Coverage on 2026-11-26, 2015–2026:
- 7 387 questions from 322 askers, all in `members`;
- 7 329 answered;
- 2 002 with co-signers.

### `members` tables

| Table | One row per | From |
|---|---|---|
| `members` | MP (`person_id` = `henkilonro` = `EdustajaHenkiloNumero`) | `kansanedustaja` |
| `member_terms` | term served (`edustajatoimet`) | ″ |
| `member_districts` | vaalipiiri period (`vaalipiirit`), `is_current` = no end date | ″ |
| `member_groups` | group membership span (`eduskuntaryhmat`), `is_current` = no end date | ″ |
| `member_minister_posts` | ministerial post with cabinet (`valtioneuvostonJasenyydet.fi`) | ″ |

Dates are ISO text; `birth_year` and `death_date` are years. Group and district codes keep the
avoindata form (`r01`, `sd01`, `vars02`; the API's `KOK01~KANSALLISEN KOKOOMUKSEN EDUSKUNTARYHMÄ`
is cut at `~` and lower-cased); mapping them to vaalit.fi party labels is left to the consumer.
`party` is `viimeisinEduskuntaryhma.nimi.en` for sitting MPs (`edustajantoimenTila = Nykyinen`),
`minister` is `nykyinenMinisteriys` being set. `sort_name` (`LajitteluNimi`) and `person_type`
(`tyyppiKoodi`) are not in the new API: they hold the avoindata values of 2026-10-08, are kept on
reload, and are NULL for anyone added later. Each member's primary source is `members.source_url`,
`https://api.eduskunta.fi/api/v1/kansanedustajat/<person_id>`.

### Members and directions on the new API

Both loaders were run into a scratch database on 2026-11-26 and diffed against the avoindata
rows; every difference is listed in `docs/reconciliation-members-directions-2026-11.md`.

**Members.** 2 677 MPs in both, same `person_id`s, same `last_name`, `full_first_names`,
`birth_year`, `birth_place`, `gender`, `home_municipality`, `party`, current group and district.
Differences:

| What | Rows | Reading |
|---|---|---|
| `profession` | 240 | 238 are the stored value cut short: trailing items are gone, mostly honorary titles (`…, rovasti`, `…, lääkintöneuvos`) but also posts (`…, yliopiston rehtori`). 2 are reworded. Taken as the source now says; the 2026-10-08 values are in `data/backup/eduskunta-2026-10-08.db`. |
| `minister` | 7 | now 19 MPs, 12 before; the 19 are exactly the open-ended `member_minister_posts` (e.g. the pääministeri and the opetusministeri). The old flag was stale. |
| `first_name` | 7 | all historical records (person_id ≥ 910 000); source edits such as `Eemil` → `Emil`, `Jussi` → `Walter Jussi`. |
| `death_date` | 3 | deaths recorded since 2026-10-08 (112, 258, 910091). |
| `mp_ended_date` | 1 | 920: `2019-04-16` (was NULL). |
| `member_groups` | 138 rows | 137 carry the group's name at the time (`Suomen kansan demokraattisen liiton eduskuntaryhmä` where avoindata said `Vasemmistoliiton eduskuntaryhmä`); code and dates unchanged. 1 (911437, 1945) changed code `kesk01` → `lkp01`. |
| `member_minister_posts` | 1 row | 923: end date `2023-06-20` (was `2023-06-19`). Besides, 36 year-only spans (`1983`–`1987`) arrive as `1983-01-01`–`1987-12-31`, a precision nobody recorded; `keep_year_precision` keeps the stored year-only row when title, cabinet and years match, so they are not changed. A post first seen in the new API keeps its dates as given (3 posts genuinely run 1 Jan–31 Dec). |
| `member_districts` | 37 persons | 18 end and 8 start dates differ; 9 persons have a different number of spans (8 × two merged into one, 1 × four into three with moved dates: 300); 2 historical names; 1 span added (910458). |
| `member_terms` | 9 persons | adjacent spans merged into one (all before 1925). |

The interrupted mandates the README noted (10 MPs with a current district but no current group)
are exactly the `edustajantoimenTila = Keskeytynyt` MPs of the new API.

**Directions.** All 10 362 votes recomputed from api.eduskunta.fi minutes, and every stored
`jaa_label`/`ei_label` came out identical (10 295 labelled). The year datasets have a `PTK`
document with `fullText` for 506 of the 508 sessions; PTK 73/2023 vp (135 votes) has a PTK with
empty `fullText` and PTK 70/2015 vp (13 votes) has no PTK at all, so 56 documents were read from
raw XML (`&quot;` entities decoded). Differences: the 2 Swedish-id votes (`PR 73/2023 rd`,
`PR 80/2019 rd`) are now `minutes_missing` instead of `not_in_minutes_or_ambiguous` (still
unlabelled), and 2 `evidence` strings lose a space before a full stop (45207, 45299).

Caveats observed in the 2026-10-06 load and the 2026-10-08 reload (3 draws, merged by `personId`):
2677 MPs both times, none added or removed. The only row that changed is person_id 1274, whose
XML had gained profession, home municipality and career between the two dates; the later version
is stored. The source of the 2705 in the table above is still unknown; `tables/counts` gives import deltas, not totals.

- **"Current" fields are not proof of a sitting MP.** 210 MPs have a current district but only 200
  a current group. The other 10 (person_id 926, 941, 963, 1310, 1340, 1387, 1400, 1451, 1487, 1494)
  have an open term and current district but no current group; the reason is not in this table.
  Decide "sitting on date D" from `member_terms`, `member_groups` and, once loaded, actual votes.
  ```sql
  SELECT person_id FROM members WHERE current_district_code IS NOT NULL AND current_group_code IS NULL;
  ```
- **`minister` is a current flag.** From avoindata it marked 12 MPs while 19 had an open-ended
  `member_minister_posts` row (e.g. an opetusministeri since 2024-07-05, flag 0). From
  api.eduskunta.fi (`nykyinenMinisteriys`) it marks those 19. Check the valtioneuvosto record
  before claiming someone is or was minister on a date.
  ```sql
  SELECT p.person_id, m.minister, p.title, p.start_date FROM member_minister_posts p
  JOIN members m USING (person_id) WHERE p.end_date IS NULL;
  ```
- **`party`** is the API's English group name, filled for current MPs only (200 rows).
- **`person_type`** (`tyyppiKoodi`) is missing for 131 records, including person_id 109 whose XML
  has terms as an MP; do not filter on it.

### `person`

```bash
.venv/bin/eduskunta person --person-id <id> --json    # or --name "Etunimi Sukunimi"; --since 2023-04-05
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

Checked by hand on 2026-10-08 against one MP's full record: the totals equal the per-choice
sums once annulled votes and the vacant-seat mismatches above are left out, and a line taken
without the MP would turn every member of an evenly split group into a deviator, so the line
includes the MP.

### `search`

```bash
.venv/bin/eduskunta search asumistu --since 2023-06-20            # votes, speeches, questions
.venv/bin/eduskunta search asumistuki asumistuen --any --group sd # either form, one group
.venv/bin/eduskunta search --matter "HE 160/2024" --kind votes --json
.venv/bin/eduskunta search --matter "VK 7/2026" --speech-type R --full-text --json  # group speeches
```

Votes, speeches and written questions by topic, matter, date and group, offline and read-only.
Each kind gives `total`, `returned` and `items[]`, newest first; `--limit` (50 per kind) cuts the
list, never the totals. `_meta` holds the dates the data covers, the definitions and what a caller
must do before claiming anything.

- **Topic:** a case-insensitive substring, å, ä and ö included, so give a stem. Several topics must
  all occur in the record; `--any` takes one. Searched: a vote's title, item title and Jaa/Ei
  labels, a speech's item title, matter title and text, and a question's title. `matched_in` names
  the columns with a hit.
- **Matter:** the exact id, with or without ` vp`.
- **Dates:** `--since` and `--until` are inclusive.
- **Group:** compared without case, spacing or trailing digits (`AT`, `kd` with a no-break space,
  `kok01`). A vote matches if the group has an MP row in it. Ministers' speeches carry no group:
  `--group` leaves them out and counts them in `without_group`.
- **Votes** carry labels, `evidence`, sources and the raw Jaa/Ei/Tyhjää/Poissa per group. No side is
  called for or against the topic. Annulled votes and votes whose MP rows do not add up are listed
  and flagged (`annulled`, `counts_match`), not dropped.
- **Speeches** come as an excerpt around the first hit; `--full-text` puts the whole text in the
  JSON.

## Analytical honesty

A "Jaa" in the eduskunta is not "in favour" either: the chair's äänestysesitys fixes what Jaa and Ei
mean for that vote (typically the committee's proposal vs a counter-proposal or a rejection
motion). Directional claims need the vote's own proposal text (`AanestysOtsikko` is often enough —
"Hylkäysehdotus Lastikka/Koskela" — but verify against the protocol URL). Never impute a vote from
party line; `Poissa` is absent, not opposed. Every claim carries its primary-source URL.

## Layout

```
eduskuntapaatokset/   package: eduskunta_api.py (api.eduskunta.fi client), api.py (old avoindata
                      client), db.py (schema), members.py, api_votes.py, reconcile.py,
                      speeches.py, questions.py, votes.py + mp_votes.py (avoindata loaders),
                      minutes.py, person.py (read-only per-MP record), search.py (read-only
                      search)
data/                 SQLite + raw cache (gitignored, never commit)
docs/                 reconciliation notes for the 2026-11 API migration
tests/
```

## License and data

The code is licensed under the GNU Affero General Public License v3.0 or later; see
[`LICENSE`](LICENSE).

The source data — votes, minutes, speeches, questions and member records — are public records
published by the Parliament of Finland through its open data APIs. This repository contains
none of them; it fetches them from the publisher.

Data derived by this tool (the SQLite database under `data/` and anything exported from it) may
be shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute it as
"eduskuntapaatokset, derived from the open data of the Parliament of Finland" and keep the
per-row source URLs, so every claim stays verifiable against the original record.
