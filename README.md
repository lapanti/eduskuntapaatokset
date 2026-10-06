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

Step 1 of `docs/handoff-2026-10.md` is done: `eduskunta load members` pages `MemberOfParliament`
(27 requests, cached) and stores every MP in `data/eduskunta.db`. Votes, MP votes, initiatives and
the join to `an external dataset` are not built yet.

```bash
.venv/bin/eduskunta load members            # --refresh bypasses the cache, --db relocates it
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
eduskuntapaatokset/   package: api.py (client), db.py (schema), members.py; later votes.py, documents.py
config/               taxonomy maps (eduskunta groups → vaalit.fi party labels; topics)
data/                 SQLite + raw cache (gitignored; personal data, never commit)
docs/                 handoff and recon notes
tests/
```
