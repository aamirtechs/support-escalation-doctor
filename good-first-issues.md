# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a worst-offenders table

Title: Show the agents with the most reopened tickets

Description: After the per-agent summary, print a short table
of the three agents with the highest reopened ticket count
(agent, reopened count, no-reply count), so a support lead can
see at a glance who needs coaching on first-contact resolution.
Ties should break by no-reply count, then by agent name.

Difficulty: Easy

Acceptance criteria: the table appears in text output with the
correct top three for the sample file (Ana, Ben, and Cara, each
with 1 reopened ticket, Cara first on the no-reply tiebreak);
JSON output is unchanged; a test checks the table rows.

## 2. Add a reopen reason breakdown

Title: Count reopens by a reason column when one is present

Description: Support exports often carry a reopen reason
column (`reopen_reason`). When that column exists, add a
per-reason count to the summary (reason, ticket count), so a
team can see whether reopens come from incomplete fixes,
waiting on the customer, or something else. When the column is
absent, the report is unchanged.

Difficulty: Easy

Acceptance criteria: a sample file with a reopen_reason column
shows the breakdown with the correct counts; without the column
no breakdown appears; a test covers both cases; README
documents the column.

## 3. Support a custom escalated statuses list

Title: Let teams define which statuses count as escalated

Description: Some helpdesks mark escalations with a status
such as `escalated` or `tier2` instead of a count or a date.
Add a --escalated-statuses flag that takes a comma separated
list of status values, and count a ticket as escalated when its
status is in that list. The existing count and date checks
still apply on top.

Difficulty: Easy

Acceptance criteria: a ticket with status `tier2` and no count
or date is flagged escalated-ticket when --escalated-statuses
tier2 is passed, and not flagged without the flag; a test
covers both cases; README documents the flag.

## 4. Add a weekly trend output

Title: Show escalations and reopens per week

Description: Add a --weekly flag that prints, after the
per-team summary, one line per ISO week (week starting date,
tickets opened, tickets escalated, tickets reopened), so a
support lead can see whether escalation and reopen rates are
rising or falling over time. Weeks are counted from the ticket
created_at date.

Difficulty: Easy

Acceptance criteria: the weekly table appears with the correct
counts for the sample file (tickets opened 2026-11-01 fall in
the week starting 2026-10-26, the ticket opened 2026-11-02
falls in the week starting 2026-11-02); JSON output is
unchanged; a test checks the weekly rows.
