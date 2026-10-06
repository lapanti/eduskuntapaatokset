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
.venv/bin/eduskunta load members            # --refresh to bypass the cache, --db to relocate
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

Caveats observed in the 2026-10-06 load (2677 MPs; the 2705 above is an older count):

- **"Current" fields are not proof of a sitting MP.** 210 MPs have a current district but only 200
  a current group. The 10 extra (e.g. Ohisalo, Toveri, Salla) appear to have left mid-term, yet
  their XML still shows an open term (reason not recorded in this table). Decide "sitting on date D" from
  `member_terms`, `member_groups` and, once loaded, actual votes.
- **`minister` is the API's flag, not the XML.** It marks 12 MPs, while 19 have an open-ended
  `member_minister_posts` row (e.g. Adlercreutz: flag 0, opetusministeri since 2024-07-05 with no
  end). Neither source is authoritative alone; check the valtioneuvosto record before claiming
  someone is or was minister on a date.
- **`party`** is the API's English group name, filled for current MPs only (200 rows).
- **`person_type`** (`tyyppiKoodi`) is missing for 131 records, including real MPs such as Jörn Donner;
  do not filter on it.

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
