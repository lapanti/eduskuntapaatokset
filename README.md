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

Skeleton. `eduskuntapaatokset.api.Client` pages any table with caching and rate limiting; nothing
is parsed or stored yet. The plan is in `docs/handoff-2026-10.md`.

## Analytical honesty

A "Jaa" in the eduskunta is not "in favour" either: the chair's äänestysesitys fixes what Jaa and Ei
mean for that vote (typically the committee's proposal vs a counter-proposal or a rejection
motion). Directional claims need the vote's own proposal text (`AanestysOtsikko` is often enough —
"Hylkäysehdotus Lastikka/Koskela" — but verify against the protocol URL). Never impute a vote from
party line; `Poissa` is absent, not opposed. Every claim carries its primary-source URL.

## Layout

```
eduskuntapaatokset/   package: api.py (client), models later: votes.py, members.py, documents.py
config/               taxonomy maps (eduskunta groups → vaalit.fi party labels; topics)
data/                 SQLite + raw cache (gitignored; personal data, never commit)
docs/                 handoff and recon notes
tests/
```
