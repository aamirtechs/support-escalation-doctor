# Changelog

## 1.0.0 - 2026-11-17

Initial release.

* Escalation and reopen audit over a support ticket CSV
  export: tickets reopened after being resolved, tickets
  escalated once or more than once, slow first escalations,
  reopened tickets with no new agent reply, and tickets
  resolved then reopened within a configurable number of
  days.
* Escalation rate, average hours from open to first
  escalation, and per-agent and per-team summary tables.
* Data quality checks: duplicate ticket ids, malformed rows,
  invalid or future timestamps, missing created and resolved
  dates, invalid escalation counts, and impossible date
  orderings (resolved before created, reopened before
  resolved, escalated before created).
* Defensive timestamp parsing (ISO 8601 with or without a
  timezone, plus common day/month/year forms); a bad row is
  reported as a finding and never crashes the run. UTF-8 BOM
  headers and extra columns handled.
* Findings carry a ticket id, a rule name, a severity (error
  or warning), and a message; errors and warnings are counted
  in the summary.
* Text and --json output, --out file output, --reopen-days,
  --max-escalations, --escalation-hours, and --as-of
  thresholds, and a --check CI gate that exits 1 on errors
  (and on warnings with --strict).
* Zero dependencies, Python 3.10 or newer.
