# CLAUDE.md

Guidance for agents working in this repo. Read `README.md` for what it is. This file holds the
rules that are easy to get wrong.

## What this repo is

Fetches eduskunta plenary roll-call votes per MP, the documents behind them, plenary speeches and
written questions from `api.eduskunta.fi` (and, for the old snapshot, `avoindata.eduskunta.fi`)
into SQLite, keyed by the eduskunta person number, so what MPs **did** can be read per person.

## Analytical honesty — binds every output

- **A raw Jaa is NOT "in favour".** What Jaa and Ei mean is fixed per vote by the chair's
  äänestysesitys. State a direction only with the vote's proposal text or protocol as evidence,
  stored next to the vote as `direction` + `evidence`, never inferred from the party line.
- **Never impute a vote.** `Poissa` and `Tyhjää` are what they say. Unanimous decisions have no
  roll call and tell nothing about individual MPs.
- **Separate confident from inferred from unknown.** MP identity comes from
  `EdustajaHenkiloNumero` (= `MemberOfParliament.personId`), never from name matching. Any join
  to another dataset by name records its match rule and confidence.
- **Every claim carries its primary-source URL** (`AanestysPoytakirjaUrl`, document URL).

## Register

Fact-first, technical-concise: lead with the fact, middle register (Google developer-documentation
style), concrete over abstract (file paths, commands, numbers), short. Reports in Finnish; code,
docs and commits in English. Never fabricate a source; mark any unsourced claim.

## Data handling

- `data/` is gitignored and never committed: it is rebuilt from the API.
- MP votes are public records, but a database joined with other data about named people can
  become a personal-data register. Check the legal basis before republishing such a join.
- Crawl politely through the clients only (`eduskunta_api.EduskuntaApi`, `api.Client`): cached,
  within the API's rate limits, identified User-Agent. The API is public and unauthenticated; do
  not hammer it.

## Git & delivery

Feature branches (`type/short-kebab`), Conventional Commits micro-commits, push after each commit,
draft PR proposed first with
`> This PR contains AI-generated code. The author has reviewed and is responsible for all AI-generated content.`
as its first line, never mark ready, never `--no-verify`. Co-author trailer on every AI commit:
`Co-Authored-By: <model name> <noreply@anthropic.com>`.
