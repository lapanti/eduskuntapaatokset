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

Steps 1–2 of `docs/handoff-2026-10.md` are done: MPs and plenary roll-call votes from 2015 on,
with what Jaa and Ei meant per vote. MP-level votes, vote documents, initiatives and the join to
`an external dataset` are not built yet.

```bash
.venv/bin/eduskunta load members      # MemberOfParliament, 27 requests
.venv/bin/eduskunta load votes        # SaliDBAanestys 2015→, ~210 requests; --from-year/--to-year
.venv/bin/eduskunta load directions   # session minutes, 1 request per session (~495)
# every load: --refresh bypasses the cache, --db relocates the database
```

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

```sql
SELECT vote_id, session_date, title, jaa_label, ei_label, evidence, minutes_url
FROM votes WHERE matter = 'HE 9/2015 vp';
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

## Analytical honesty

A "Jaa" in the eduskunta is not "in favour" either: the chair's äänestysesitys fixes what Jaa and Ei
mean for that vote (typically the committee's proposal vs a counter-proposal or a rejection
motion). Directional claims need the vote's own proposal text (`AanestysOtsikko` is often enough —
"Hylkäysehdotus Lastikka/Koskela" — but verify against the protocol URL). Never impute a vote from
party line; `Poissa` is absent, not opposed. Every claim carries its primary-source URL.

## Layout

```
eduskuntapaatokset/   package: api.py (client), db.py (schema), members.py, votes.py, minutes.py
config/               taxonomy maps (eduskunta groups → vaalit.fi party labels; topics)
data/                 SQLite + raw cache (gitignored; personal data, never commit)
docs/                 handoff and recon notes
tests/
```
