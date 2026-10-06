# CLAUDE.md

Guidance for agents working in this repo. Read `README.md` for what it is and
`docs/handoff-2026-10.md` for the plan. This file holds the rules that are easy to get wrong.

## What this repo is

Fetches eduskunta plenary roll-call votes per MP, the documents behind them and signed initiatives
from `avoindata.eduskunta.fi` into SQLite, to compare what MPs **did** with what they **said** in
election compasses (`../an external dataset`). Sibling of `a sibling repository`; keep the two repos'
conventions aligned and reuse its ideas (sourced `direction` per vote, confident/inferred/unknown
separation) rather than inventing new ones.

## Analytical honesty — binds every output

- **A raw Jaa is NOT "in favour".** What Jaa and Ei mean is fixed per vote by the chair's
  äänestysesitys. State a direction only with the vote's proposal text or protocol as evidence,
  stored next to the vote as `direction` + `evidence`, never inferred from the party line.
- **Never impute a vote.** `Poissa` and `Tyhjää` are what they say. Unanimous decisions have no
  roll call and tell nothing about individual MPs.
- **Separate confident from inferred from unknown.** MP identity comes from
  `EdustajaHenkiloNumero` (= `MemberOfParliament.personId`), never from name matching, except at
  the join to vaalit.fi candidates, where the match rule and its confidence are recorded.
- **Every claim carries its primary-source URL** (`AanestysPoytakirjaUrl`, document URL).

## Content delivery

Fact-first / technical-concise register, as in `a sibling repository/CLAUDE.md` and
`../a notes repository/.claude/output-styles/technical-concise.md`. Reports in Finnish; code, docs and
commits in English. Never fabricate a source.

## Data handling

- `data/` is gitignored: MP votes are public, but joined with compass answers they become profiles
  of named people. Private, local analysis only; no republishing without a legal look.
- Crawl politely through `eduskuntapaatokset.api.Client` only: cached, ≤ 2 req/s, identified
  User-Agent. The API is public and unauthenticated; do not hammer it.

## Git & delivery

Same as `a sibling repository`: feature branches (`type/short-kebab`), Conventional Commits micro-commits,
push after each commit, draft PR proposed first with the AI-generated-code notice as its first line,
never mark ready, never `--no-verify`. Co-author trailer: the one the session's system reminder gives.
