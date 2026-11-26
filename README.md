# support-escalation-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/support-escalation-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/support-escalation-doctor/issues)

A zero-dependency Python CLI that audits a support ticket CSV
export for escalation and reopen problems: tickets reopened
after being resolved, tickets escalated once or more than once,
slow first escalations, reopened tickets with no new agent
reply, tickets resolved then reopened within N days, duplicate
ticket ids, malformed rows, and invalid or future timestamps.
It also prints the escalation rate and a per-agent summary
table, so a support lead can see who escalates most and whose
reopened tickets sit unanswered.

Zendesk and Freshdesk report escalations and reopens only
inside their own dashboards, and neither offers an offline
audit of a raw export. A ticket that bounces between agents,
gets escalated three times, or reopens with no reply is
usually a process failure, not a hard customer, and it only
shows up when someone reads the export line by line. This
tool is that read: it flags every problem with a rule name and
a severity, and never touches your helpdesk.

## Install

Requires Python 3.10 or newer. No dependencies beyond the
standard library.

```bash
pip install support-escalation-doctor
```

Or run it straight from the source checkout:

```bash
python3 support_escalation_doctor.py examples/tickets.csv
```

## Input format

A CSV export with a header row. Columns used: `id` (or
`ticket_id`), `status`, `agent`, `team`, `created_at`,
`resolved_at`, `reopened_at`, `escalation_count`,
`escalated_at`, and `last_agent_reply_at`. Extra columns are
ignored, so a full ticket export works as-is. A UTF-8 BOM
header is handled. Only `id` and `created_at` are required;
the other columns are optional, and the checks that need a
missing column are skipped.

`created_at` also accepts `created` or `opened_at` as the
column name, `resolved_at` also accepts `resolved` or
`solved_at`, and `last_agent_reply_at` also accepts
`last_reply_at` or `last_agent_response_at`.

Timestamps accept ISO 8601 with or without a timezone
(`2026-11-01 09:00`, `2026-11-01T09:30:00Z`,
`2026-11-01`), plus day/month/year and month/day/year
forms. A timestamp with no timezone is read as UTC.

```csv
id,subject,status,agent,team,created_at,resolved_at,reopened_at,escalation_count,escalated_at,last_agent_reply_at
T-101,Refund not received,solved,Ana,Billing,2026-11-01 09:00,2026-11-02 10:00,,0,,2026-11-02 09:30
T-102,Invoice is wrong,solved,Ben,Billing,2026-11-01 08:00,2026-11-03 12:00,,1,2026-11-03 10:00,2026-11-03 11:00
T-103,Order never arrived,open,Ana,Billing,2026-11-01 09:00,2026-11-02 09:00,2026-11-04 09:00,0,,2026-11-05 10:00
T-104,App crashes on login,open,Cara,Tech,2026-11-01 10:00,2026-11-02 09:00,2026-11-05 09:00,0,,2026-11-02 08:00
T-105,Data export is broken,solved,Dan,Tech,2026-11-01 09:00,2026-11-06 10:00,,3,2026-11-01 12:00,2026-11-06 09:00
```

## What it checks

Errors, the ones that mean broken data or a stuck customer:

* `reopened-no-reply`: a ticket reopened after resolving
  with no agent reply since the reopen, so the customer is
  waiting.
* `escalation-limit-exceeded`: a ticket escalated more times
  than `--max-escalations` (default 2).
* `duplicate-ticket-id`: the same ticket id twice in the
  export.
* `malformed-row`: a row with the wrong number of fields.
  The row is skipped and reported, never a crash.
* `invalid-timestamp`: a date field that matches no known
  format. The row is still audited on the fields that did
  parse.
* `future-timestamp`: a date after `--as-of` (default now).
* `missing-timestamp`: an empty `created_at`, so the ticket
  has no open date to measure against.
* `missing-resolved-date`: a ticket with status solved,
  resolved, or closed but no `resolved_at`.
* `invalid-escalation-count`: an `escalation_count` that is
  not a whole number. It is treated as 0.
* `resolved-before-created`: `resolved_at` earlier than
  `created_at`.
* `reopened-before-resolved`: `reopened_at` earlier than
  `resolved_at`.
* `escalated-before-created`: `escalated_at` earlier than
  `created_at`.

Warnings, patterns worth investigating:

* `reopened-ticket`: a ticket reopened after being resolved.
* `quick-reopen`: a ticket reopened within `--reopen-days`
  (default 7) of being resolved.
* `escalated-ticket`: a ticket escalated at least once.
* `multiple-escalations`: a ticket escalated two or more
  times.
* `slow-first-escalation`: the first escalation came more
  than `--escalation-hours` (default 24) after the ticket
  opened.
* `escalation-count-mismatch`: `escalation_count` says the
  ticket was escalated but `escalated_at` is empty, or the
  other way round.
* `escalation-after-resolved`: `escalated_at` is after
  `resolved_at` with no reopen in between, so the escalation
  looks misdated.
* `missing-agent`: a ticket with no agent assigned, so it
  cannot be counted in the per-agent summary.

The summary reports the escalation rate (escalated tickets
divided by all tickets), the average hours from open to first
escalation, and per-agent and per-team tables.

## Usage

```bash
python3 support_escalation_doctor.py examples/tickets.csv --as-of 2026-11-17
```

Captured output:

```
ERROR [duplicate-ticket-id] T-101: ticket id appears more than once in the export
ERROR [invalid-timestamp] T-107: created_at 'not-a-date' is not a readable date
ERROR [future-timestamp] T-108: created_at 2026-12-01 09:00 is after the as-of date 2026-11-17 00:00
ERROR [malformed-row] row 15: row has 12 fields but the header has 11, so the row was skipped
ERROR [invalid-escalation-count] T-115: escalation_count 'many' is not a whole number, so it was treated as 0
WARNING [escalated-ticket] T-102: ticket was escalated 1 time
WARNING [slow-first-escalation] T-102: first escalation came 50.0 hours after the ticket opened, over the limit of 24 hours
WARNING [reopened-ticket] T-103: ticket was reopened after being resolved
WARNING [quick-reopen] T-103: ticket was reopened 2.0 days after being resolved, within the 7 day window
WARNING [reopened-ticket] T-104: ticket was reopened after being resolved
WARNING [quick-reopen] T-104: ticket was reopened 3.0 days after being resolved, within the 7 day window
ERROR [reopened-no-reply] T-104: ticket was reopened on 2026-11-05 09:00 and no agent has replied since, so the customer is waiting
WARNING [escalated-ticket] T-105: ticket was escalated 3 times
WARNING [multiple-escalations] T-105: ticket was escalated 3 times
ERROR [escalation-limit-exceeded] T-105: ticket was escalated 3 times, over the limit of 2
ERROR [resolved-before-created] T-109: resolved_at 2026-11-04 09:00 is before created_at 2026-11-05 09:00
ERROR [reopened-before-resolved] T-110: reopened_at 2026-11-05 09:00 is before resolved_at 2026-11-06 09:00
WARNING [reopened-ticket] T-110: ticket was reopened after being resolved
WARNING [escalation-count-mismatch] T-111: escalation_count is 2 but escalated_at is empty, so the first escalation cannot be dated
WARNING [escalated-ticket] T-111: ticket was escalated 2 times
WARNING [multiple-escalations] T-111: ticket was escalated 2 times
WARNING [escalation-after-resolved] T-112: escalated_at 2026-11-04 10:00 is after resolved_at 2026-11-03 09:00 with no reopen in between, so the escalation looks misdated
WARNING [escalation-count-mismatch] T-112: escalated_at is set but escalation_count is 0, so the count and the date disagree
WARNING [escalated-ticket] T-112: ticket was escalated 1 time
WARNING [slow-first-escalation] T-112: first escalation came 73.0 hours after the ticket opened, over the limit of 24 hours
WARNING [missing-agent] T-113: ticket has no agent assigned, so it cannot be counted in the per-agent summary
ERROR [missing-resolved-date] T-116: status is solved but resolved_at is empty, so the resolution cannot be dated
ERROR [escalated-before-created] T-117: escalated_at 2026-11-01 09:00 is before created_at 2026-11-02 09:00
WARNING [escalated-ticket] T-117: ticket was escalated 1 time

Tickets: 17, findings: 29, errors: 11, warnings: 18
Reopened: 3, escalated: 5, escalation rate: 29.4%
Average hours to first escalation: 42.0

Per-agent summary:
agent        tickets  escalated  reopened  no-reply  avg hours
(unassigned)       1          0         0         0          -
Ana                6          0         1         0          -
Ben                3          1         1         0       50.0
Cara               4          1         1         1          -
Dan                3          3         0         0       38.0

Per-team summary:
Billing: 9 tickets, 1 escalated, 2 reopened
Tech: 8 tickets, 4 escalated, 1 reopened
```

The sample has 18 rows; the malformed row 15 is skipped, so
17 tickets are audited. The headline numbers are a 29.4%
escalation rate (5 of 17 tickets), 3 reopened tickets, and an
average of 42.0 hours from open to first escalation. The
per-agent table shows Dan escalated all 3 of his tickets,
while Cara holds the one reopened ticket with no reply
(T-104). The Tech team escalated 4 of its 8 tickets, against
1 of 9 for Billing.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 support_escalation_doctor.py examples/tickets.csv --as-of 2026-11-17 --check
```

On `examples/clean.csv`, three clean tickets, it exits 0:

```
Tickets: 3, findings: 0, errors: 0, warnings: 0
Reopened: 0, escalated: 0, escalation rate: 0.0%
Average hours to first escalation: none

Per-agent summary:
agent        tickets  escalated  reopened  no-reply  avg hours
Ana                1          0         0         0          -
Ben                1          0         0         0          -
Cara               1          0         0         0          -

Per-team summary:
Billing: 2 tickets, 0 escalated, 0 reopened
Tech: 1 tickets, 0 escalated, 0 reopened

All tickets clean.
```

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one escalated ticket and
one reopened ticket, so it passes `--check` (exit 0) and
fails `--check --strict` (exit 1). With a wider reopen
window the reopen counts as quick too:

```bash
python3 support_escalation_doctor.py examples/warnings-only.csv --as-of 2026-11-17 --reopen-days 30
```

Captured output:

```
WARNING [escalated-ticket] T-301: ticket was escalated 1 time
WARNING [reopened-ticket] T-302: ticket was reopened after being resolved
WARNING [quick-reopen] T-302: ticket was reopened 10.0 days after being resolved, within the 30 day window

Tickets: 2, findings: 3, errors: 0, warnings: 3
Reopened: 1, escalated: 1, escalation rate: 50.0%
Average hours to first escalation: 3.0

Per-agent summary:
agent        tickets  escalated  reopened  no-reply  avg hours
Ana                1          1         0         0        3.0
Ben                1          0         1         0          -

Per-team summary:
Billing: 2 tickets, 1 escalated, 1 reopened
```

`--json` emits the summary, the per-agent and per-team
tables, and the findings as JSON, and `--out` writes the
report to a file.

## Options

| Flag | Meaning |
| --- | --- |
| `--reopen-days` | A reopen within this many days of resolution is a quick reopen (default: 7) |
| `--max-escalations` | Most escalations allowed per ticket (default: 2) |
| `--escalation-hours` | A first escalation later than this many hours after opening is slow (default: 24) |
| `--as-of` | Date to compare timestamps against, for example 2026-11-17 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A bad timestamp is an invalid-timestamp error, and the row
  is still audited on the fields that did parse, so one bad
  date never hides the other problems on the ticket.
* An escalation dated before the ticket opened is excluded
  from the average hours to first escalation, so a misdated
  row cannot drag the average negative.
* A ticket is counted as escalated when either
  `escalation_count` is above 0 or `escalated_at` is set,
  and as reopened when `reopened_at` is set or the status is
  reopened. When the count and the date disagree, that is
  itself a warning.
* A reopened ticket counts as no-reply when the last agent
  reply is empty or is dated on or before the reopen, so a
  reply sent before the customer reopened does not clear it.
* A blank line in the file is skipped silently. A ticket
  with no agent is grouped under `(unassigned)` in the
  per-agent table, and a ticket with no team under
  `(no team)`.
* `--as-of` makes runs reproducible: without it, the
  future-timestamp check compares against the current time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

86 tests, all passing: timestamp parsing, escalation count
parsing, header aliases and BOM handling, malformed rows,
duplicate ids, invalid and future timestamps, reopen rules
and the no-reply check, escalation rules and limits, slow
first escalation, date ordering checks, missing fields,
summary counts, per-agent and per-team tables, text and JSON
output, and `--check` and `--strict` exit codes. The same 86
tests pass under pytest.

## License

MIT. See [LICENSE](LICENSE).
