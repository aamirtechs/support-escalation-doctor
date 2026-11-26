"""Tests for support-escalation-doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import support_escalation_doctor as sed

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")

AS_OF = datetime(2026, 11, 17, tzinfo=timezone.utc)

HEADER = ("id,subject,status,agent,team,created_at,resolved_at,"
          "reopened_at,escalation_count,escalated_at,"
          "last_agent_reply_at\n")


def write_csv(content):
    """Write content to a temp CSV file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(content)
    handle.close()
    return handle.name


def row(ticket_id="T-1", status="open", agent="Ana", team="Billing",
        created="2026-11-01 09:00", resolved="", reopened="",
        count="0", escalated="", reply="2026-11-01 10:00"):
    """Build one CSV row with the standard columns."""
    return ",".join([ticket_id, "Subject", status, agent, team,
                     created, resolved, reopened, count, escalated,
                     reply]) + "\n"


def parse(content, as_of=AS_OF):
    """Parse CSV content and return (tickets, findings)."""
    return sed.parse_csv(write_csv(content), as_of)


def audit(content, **kwargs):
    """Parse CSV content and audit it, returning all findings."""
    tickets, findings = parse(content)
    findings.extend(sed.audit(tickets, **kwargs))
    return tickets, findings


def rules(findings):
    """Return the sorted rule names of a findings list."""
    return sorted(item.rule for item in findings)


def by_rule(findings, rule):
    """Return the findings with one rule name."""
    return [item for item in findings if item.rule == rule]


class TestParseTimestamp(unittest.TestCase):
    def test_iso_with_space(self):
        parsed = sed.parse_timestamp("2026-11-01 09:30")
        self.assertEqual(parsed,
                         datetime(2026, 11, 1, 9, 30,
                                  tzinfo=timezone.utc))

    def test_iso_with_t(self):
        parsed = sed.parse_timestamp("2026-11-01T09:30:00")
        self.assertEqual(parsed.hour, 9)
        self.assertEqual(parsed.minute, 30)

    def test_iso_with_z(self):
        parsed = sed.parse_timestamp("2026-11-01T09:30:00Z")
        self.assertEqual(parsed.tzinfo, timezone.utc)

    def test_date_only(self):
        parsed = sed.parse_timestamp("2026-11-01")
        self.assertEqual(parsed,
                         datetime(2026, 11, 1, tzinfo=timezone.utc))

    def test_slash_format(self):
        parsed = sed.parse_timestamp("01/11/2026 09:30")
        self.assertEqual(parsed.day, 1)
        self.assertEqual(parsed.month, 11)

    def test_whitespace_is_stripped(self):
        self.assertIsNotNone(sed.parse_timestamp(" 2026-11-01 "))

    def test_empty_returns_none(self):
        self.assertIsNone(sed.parse_timestamp(""))
        self.assertIsNone(sed.parse_timestamp("   "))
        self.assertIsNone(sed.parse_timestamp(None))

    def test_garbage_returns_none(self):
        self.assertIsNone(sed.parse_timestamp("not-a-date"))
        self.assertIsNone(sed.parse_timestamp("2026-13-40"))

    def test_naive_is_utc(self):
        parsed = sed.parse_timestamp("2026-11-01 09:00")
        self.assertEqual(parsed.tzinfo, timezone.utc)


class TestParseEscalationCount(unittest.TestCase):
    def test_empty_is_zero(self):
        self.assertEqual(sed.parse_escalation_count(""), (0, True))
        self.assertEqual(sed.parse_escalation_count(None), (0, True))

    def test_valid_number(self):
        self.assertEqual(sed.parse_escalation_count("3"), (3, True))

    def test_word_is_invalid(self):
        self.assertEqual(sed.parse_escalation_count("many"),
                         (0, False))

    def test_decimal_is_invalid(self):
        self.assertEqual(sed.parse_escalation_count("1.5"), (0, False))

    def test_negative_is_invalid(self):
        self.assertEqual(sed.parse_escalation_count("-1"), (0, False))


class TestParseCsv(unittest.TestCase):
    def test_header_aliases(self):
        content = ("ticket_id,created,agent\n"
                   "T-1,2026-11-01 09:00,Ana\n")
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0]["id"], "T-1")
        self.assertEqual(findings, [])

    def test_bom_header(self):
        content = "\ufeff" + HEADER + row()
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(findings, [])

    def test_blank_lines_skipped(self):
        content = HEADER + "\n" + row() + "\n"
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(findings, [])

    def test_missing_id_column(self):
        content = "subject,created_at\nSubject,2026-11-01 09:00\n"
        with self.assertRaises(ValueError):
            parse(content)

    def test_missing_created_column(self):
        content = "id,subject\nT-1,Subject\n"
        with self.assertRaises(ValueError):
            parse(content)

    def test_empty_file(self):
        with self.assertRaises(ValueError):
            parse("")

    def test_missing_file(self):
        with self.assertRaises(ValueError):
            sed.parse_csv("/tmp/no-such-file-sed.csv", AS_OF)

    def test_malformed_row_skipped(self):
        content = HEADER + row() + "T-2,Subject,open\n"
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(rules(findings), ["malformed-row"])
        self.assertEqual(findings[0].severity, "error")

    def test_duplicate_ticket_id(self):
        content = HEADER + row("T-1") + row("T-1")
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 2)
        self.assertEqual(rules(findings), ["duplicate-ticket-id"])

    def test_invalid_created_timestamp(self):
        content = HEADER + row(created="not-a-date")
        tickets, findings = parse(content)
        self.assertEqual(rules(findings), ["invalid-timestamp"])
        self.assertIsNone(tickets[0]["created_at"])

    def test_invalid_resolved_timestamp(self):
        content = HEADER + row(resolved="yesterday-ish")
        tickets, findings = parse(content)
        self.assertEqual(rules(findings), ["invalid-timestamp"])

    def test_future_timestamp(self):
        content = HEADER + row(created="2026-12-01 09:00")
        tickets, findings = parse(content)
        self.assertEqual(rules(findings), ["future-timestamp"])

    def test_future_resolved_timestamp(self):
        content = HEADER + row(resolved="2026-12-01 09:00")
        tickets, findings = parse(content)
        self.assertEqual(rules(findings), ["future-timestamp"])

    def test_missing_created_date(self):
        content = HEADER + row(created="")
        tickets, findings = parse(content)
        self.assertEqual(rules(findings), ["missing-timestamp"])

    def test_invalid_escalation_count(self):
        content = HEADER + row(count="many")
        tickets, findings = parse(content)
        self.assertEqual(rules(findings),
                         ["invalid-escalation-count"])
        self.assertEqual(tickets[0]["escalation_count"], 0)

    def test_extra_columns_ignored(self):
        content = (HEADER.rstrip("\n") + ",notes\n"
                   + row().rstrip("\n") + ",free text\n")
        tickets, findings = parse(content)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(findings, [])

    def test_as_of_boundary_not_future(self):
        content = HEADER + row(created="2026-11-17 00:00")
        tickets, findings = parse(content)
        self.assertEqual(findings, [])


class TestAuditReopened(unittest.TestCase):
    def test_clean_ticket_no_findings(self):
        tickets, findings = audit(
            HEADER + row(status="solved",
                         resolved="2026-11-02 10:00"))
        self.assertEqual(findings, [])

    def test_reopened_ticket_warning(self):
        tickets, findings = audit(
            HEADER + row(resolved="2026-11-02 09:00",
                         reopened="2026-11-12 09:00",
                         reply="2026-11-13 10:00"))
        self.assertEqual(rules(findings), ["reopened-ticket"])

    def test_quick_reopen_within_window(self):
        tickets, findings = audit(
            HEADER + row(resolved="2026-11-02 09:00",
                         reopened="2026-11-04 09:00",
                         reply="2026-11-05 10:00"))
        self.assertEqual(rules(findings),
                         ["quick-reopen", "reopened-ticket"])

    def test_reopen_after_window_not_quick(self):
        tickets, findings = audit(
            HEADER + row(resolved="2026-11-02 09:00",
                         reopened="2026-11-10 09:00",
                         reply="2026-11-11 10:00"))
        self.assertEqual(rules(findings), ["reopened-ticket"])

    def test_quick_reopen_window_is_configurable(self):
        content = HEADER + row(resolved="2026-11-02 09:00",
                               reopened="2026-11-04 09:00",
                               reply="2026-11-05 10:00")
        tickets, findings = audit(content, reopen_days=1)
        self.assertEqual(rules(findings), ["reopened-ticket"])

    def test_reopened_no_reply_error(self):
        tickets, findings = audit(
            HEADER + row(resolved="2026-11-02 09:00",
                         reopened="2026-11-05 09:00",
                         reply="2026-11-02 08:00"))
        self.assertEqual(
            rules(findings),
            ["quick-reopen", "reopened-no-reply", "reopened-ticket"])
        self.assertEqual(
            by_rule(findings, "reopened-no-reply")[0].severity,
            "error")

    def test_reopened_no_reply_when_reply_empty(self):
        tickets, findings = audit(
            HEADER + row(resolved="2026-11-02 09:00",
                         reopened="2026-11-05 09:00", reply=""))
        self.assertIn("reopened-no-reply", rules(findings))

    def test_reply_after_reopen_clears_no_reply(self):
        tickets, findings = audit(
            HEADER + row(resolved="2026-11-02 09:00",
                         reopened="2026-11-05 09:00",
                         reply="2026-11-05 10:00"))
        self.assertNotIn("reopened-no-reply", rules(findings))

    def test_reopened_status_without_date(self):
        tickets, findings = audit(
            HEADER + row(status="reopened",
                         resolved="2026-11-02 09:00"))
        self.assertEqual(rules(findings), ["reopened-ticket"])

    def test_reopened_before_resolved(self):
        tickets, findings = audit(
            HEADER + row(resolved="2026-11-06 09:00",
                         reopened="2026-11-05 09:00",
                         reply="2026-11-06 10:00"))
        self.assertIn("reopened-before-resolved", rules(findings))
        self.assertEqual(
            by_rule(findings, "reopened-before-resolved")[0].severity,
            "error")


class TestAuditEscalation(unittest.TestCase):
    def test_escalated_once_warning(self):
        tickets, findings = audit(
            HEADER + row(count="1", escalated="2026-11-01 12:00"))
        self.assertEqual(rules(findings), ["escalated-ticket"])

    def test_multiple_escalations(self):
        tickets, findings = audit(
            HEADER + row(count="2", escalated="2026-11-01 12:00"))
        self.assertEqual(
            rules(findings),
            ["escalated-ticket", "multiple-escalations"])

    def test_escalation_limit_exceeded(self):
        tickets, findings = audit(
            HEADER + row(count="3", escalated="2026-11-01 12:00"))
        self.assertIn("escalation-limit-exceeded", rules(findings))
        self.assertEqual(
            by_rule(findings, "escalation-limit-exceeded")[0].severity,
            "error")

    def test_escalation_limit_is_configurable(self):
        content = HEADER + row(count="3",
                               escalated="2026-11-01 12:00")
        tickets, findings = audit(content, max_escalations=5)
        self.assertNotIn("escalation-limit-exceeded", rules(findings))

    def test_slow_first_escalation(self):
        tickets, findings = audit(
            HEADER + row(count="1", escalated="2026-11-03 10:00"))
        self.assertIn("slow-first-escalation", rules(findings))

    def test_fast_first_escalation_not_slow(self):
        tickets, findings = audit(
            HEADER + row(count="1", escalated="2026-11-01 12:00"))
        self.assertNotIn("slow-first-escalation", rules(findings))

    def test_slow_threshold_is_configurable(self):
        content = HEADER + row(count="1",
                               escalated="2026-11-03 10:00")
        tickets, findings = audit(content, escalation_hours=72)
        self.assertNotIn("slow-first-escalation", rules(findings))

    def test_escalated_before_created(self):
        tickets, findings = audit(
            HEADER + row(created="2026-11-02 09:00", count="1",
                         escalated="2026-11-01 09:00"))
        self.assertIn("escalated-before-created", rules(findings))

    def test_escalation_after_resolved(self):
        tickets, findings = audit(
            HEADER + row(status="solved",
                         resolved="2026-11-03 09:00", count="1",
                         escalated="2026-11-04 10:00"))
        self.assertIn("escalation-after-resolved", rules(findings))

    def test_escalation_after_reopen_is_fine(self):
        tickets, findings = audit(
            HEADER + row(status="open",
                         resolved="2026-11-02 09:00",
                         reopened="2026-11-03 09:00", count="1",
                         escalated="2026-11-04 10:00",
                         reply="2026-11-04 11:00"))
        self.assertNotIn("escalation-after-resolved", rules(findings))

    def test_count_without_date_mismatch(self):
        tickets, findings = audit(HEADER + row(count="2"))
        self.assertIn("escalation-count-mismatch", rules(findings))

    def test_date_without_count_mismatch(self):
        tickets, findings = audit(
            HEADER + row(count="0", escalated="2026-11-01 12:00"))
        self.assertIn("escalation-count-mismatch", rules(findings))
        self.assertIn("escalated-ticket", rules(findings))

    def test_escalated_message_uses_singular(self):
        tickets, findings = audit(
            HEADER + row(count="0", escalated="2026-11-01 12:00"))
        message = by_rule(findings, "escalated-ticket")[0].message
        self.assertIn("1 time", message)
        self.assertNotIn("1 times", message)


class TestAuditDatesAndFields(unittest.TestCase):
    def test_resolved_before_created(self):
        tickets, findings = audit(
            HEADER + row(created="2026-11-05 09:00",
                         resolved="2026-11-04 09:00"))
        self.assertEqual(rules(findings), ["resolved-before-created"])

    def test_missing_resolved_date(self):
        tickets, findings = audit(HEADER + row(status="solved"))
        self.assertEqual(rules(findings), ["missing-resolved-date"])

    def test_open_ticket_needs_no_resolved_date(self):
        tickets, findings = audit(HEADER + row(status="open"))
        self.assertEqual(findings, [])

    def test_missing_agent_warning(self):
        tickets, findings = audit(HEADER + row(agent=""))
        self.assertEqual(rules(findings), ["missing-agent"])

    def test_closed_status_counts_as_resolved(self):
        tickets, findings = audit(HEADER + row(status="closed"))
        self.assertEqual(rules(findings), ["missing-resolved-date"])

    def test_bad_created_date_skips_time_checks(self):
        tickets, findings = audit(
            HEADER + row(created="not-a-date", count="1",
                         escalated="2026-11-01 12:00"))
        self.assertEqual(
            rules(findings),
            ["escalated-ticket", "invalid-timestamp"])


class TestSummarize(unittest.TestCase):
    def test_summary_counts(self):
        tickets, findings = audit(
            HEADER
            + row("T-1", status="solved",
                  resolved="2026-11-02 10:00")
            + row("T-2", count="1", escalated="2026-11-01 12:00")
            + row("T-3", resolved="2026-11-02 09:00",
                  reopened="2026-11-04 09:00",
                  reply="2026-11-05 10:00"))
        summary = sed.summarize(tickets, findings)
        self.assertEqual(summary["tickets"], 3)
        self.assertEqual(summary["escalated"], 1)
        self.assertEqual(summary["reopened"], 1)
        self.assertEqual(summary["escalation_rate"], 33.3)
        self.assertEqual(summary["avg_hours_to_first_escalation"], 3.0)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 3)

    def test_empty_summary(self):
        summary = sed.summarize([], [])
        self.assertEqual(summary["tickets"], 0)
        self.assertEqual(summary["escalation_rate"], 0.0)
        self.assertIsNone(summary["avg_hours_to_first_escalation"])
        self.assertEqual(summary["per_agent"], [])
        self.assertEqual(summary["per_team"], [])

    def test_per_agent_table(self):
        tickets, findings = audit(
            HEADER
            + row("T-1", agent="Ana", count="1",
                  escalated="2026-11-01 12:00")
            + row("T-2", agent="Ana")
            + row("T-3", agent="Ben", resolved="2026-11-02 09:00",
                  reopened="2026-11-05 09:00",
                  reply="2026-11-02 08:00"))
        summary = sed.summarize(tickets, findings)
        agents = {row["agent"]: row for row in summary["per_agent"]}
        self.assertEqual(agents["Ana"]["tickets"], 2)
        self.assertEqual(agents["Ana"]["escalated"], 1)
        self.assertEqual(agents["Ana"]["avg_hours_to_escalation"], 3.0)
        self.assertEqual(agents["Ben"]["reopened"], 1)
        self.assertEqual(agents["Ben"]["no_reply"], 1)
        self.assertIsNone(agents["Ben"]["avg_hours_to_escalation"])

    def test_per_team_table(self):
        tickets, findings = audit(
            HEADER
            + row("T-1", team="Billing", count="1",
                  escalated="2026-11-01 12:00")
            + row("T-2", team="Tech"))
        summary = sed.summarize(tickets, findings)
        teams = {row["team"]: row for row in summary["per_team"]}
        self.assertEqual(teams["Billing"]["escalated"], 1)
        self.assertEqual(teams["Tech"]["tickets"], 1)

    def test_unassigned_agent_grouped(self):
        tickets, findings = audit(HEADER + row(agent=""))
        summary = sed.summarize(tickets, findings)
        self.assertEqual(summary["per_agent"][0]["agent"],
                         "(unassigned)")

    def test_avg_hours_ignores_bad_escalation(self):
        tickets, findings = audit(
            HEADER
            + row("T-1", created="2026-11-02 09:00", count="1",
                  escalated="2026-11-01 09:00")
            + row("T-2", count="1", escalated="2026-11-01 12:00"))
        summary = sed.summarize(tickets, findings)
        self.assertEqual(summary["avg_hours_to_first_escalation"], 3.0)


class TestRender(unittest.TestCase):
    def test_text_render_clean(self):
        summary = sed.summarize([], [])
        text = sed.render_text([], [], summary)
        self.assertIn("Tickets: 0", text)
        self.assertIn("All tickets clean.", text)

    def test_json_render_shape(self):
        tickets, findings = audit(HEADER + row(count="1",
                                               escalated="2026-11-01 12:00"))
        summary = sed.summarize(tickets, findings)
        data = json.loads(sed.render_json(tickets, findings, summary))
        self.assertEqual(data["tickets"], 1)
        self.assertEqual(len(data["findings"]), 1)
        self.assertEqual(data["findings"][0]["rule"],
                         "escalated-ticket")
        self.assertEqual(data["findings"][0]["severity"], "warning")
        self.assertIn("per_agent", data)
        self.assertIn("per_team", data)

    def test_finding_string(self):
        finding = sed.Finding("T-1", "escalated-ticket", "warning",
                              "ticket was escalated 1 time")
        self.assertEqual(str(finding),
                         "WARNING [escalated-ticket] T-1: ticket was "
                         "escalated 1 time")


class TestCli(unittest.TestCase):
    def run_main(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = sed.main(argv)
        return code, buffer.getvalue()

    def test_check_exit_on_errors(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "tickets.csv"),
            "--as-of", "2026-11-17", "--check"])
        self.assertEqual(code, 1)

    def test_clean_passes_check(self):
        code, output = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--as-of", "2026-11-17", "--check"])
        self.assertEqual(code, 0)
        self.assertIn("All tickets clean.", output)

    def test_warnings_only_passes_check(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "warnings-only.csv"),
            "--as-of", "2026-11-17", "--check"])
        self.assertEqual(code, 0)

    def test_warnings_only_fails_strict(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "warnings-only.csv"),
            "--as-of", "2026-11-17", "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_strict_without_check_passes(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "warnings-only.csv"),
            "--as-of", "2026-11-17", "--strict"])
        self.assertEqual(code, 0)

    def test_json_flag(self):
        code, output = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--as-of", "2026-11-17", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(output)
        self.assertEqual(data["tickets"], 3)

    def test_out_flag(self):
        path = os.path.join(tempfile.gettempdir(), "sed-report.txt")
        code, output = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--as-of", "2026-11-17", "--out", path])
        self.assertEqual(code, 0)
        self.assertEqual(output, "")
        with open(path, encoding="utf-8") as handle:
            self.assertIn("All tickets clean.", handle.read())

    def test_missing_file_exit_2(self):
        code, _ = self.run_main(["/tmp/no-such-file-sed.csv"])
        self.assertEqual(code, 2)

    def test_bad_as_of_exit_2(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--as-of", "not-a-date"])
        self.assertEqual(code, 2)

    def test_negative_reopen_days_exit_2(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--reopen-days", "-1"])
        self.assertEqual(code, 2)

    def test_negative_max_escalations_exit_2(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--max-escalations", "-1"])
        self.assertEqual(code, 2)

    def test_negative_escalation_hours_exit_2(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--escalation-hours", "-1"])
        self.assertEqual(code, 2)

    def test_max_escalations_flag_changes_result(self):
        code, _ = self.run_main([
            os.path.join(EXAMPLES, "tickets.csv"),
            "--as-of", "2026-11-17", "--check",
            "--max-escalations", "5"])
        self.assertEqual(code, 1)

    def test_reopen_days_flag(self):
        code, output = self.run_main([
            os.path.join(EXAMPLES, "warnings-only.csv"),
            "--as-of", "2026-11-17", "--reopen-days", "30"])
        self.assertEqual(code, 0)
        self.assertIn("quick-reopen", output)


class TestExampleFiles(unittest.TestCase):
    def test_sample_counts(self):
        tickets, findings = parse(
            open(os.path.join(EXAMPLES, "tickets.csv"),
                 encoding="utf-8").read())
        findings.extend(sed.audit(tickets))
        summary = sed.summarize(tickets, findings)
        self.assertEqual(summary["tickets"], 17)
        self.assertEqual(summary["findings"], 29)
        self.assertEqual(summary["errors"], 11)
        self.assertEqual(summary["warnings"], 18)
        self.assertEqual(summary["reopened"], 3)
        self.assertEqual(summary["escalated"], 5)
        self.assertEqual(summary["escalation_rate"], 29.4)
        self.assertEqual(
            summary["avg_hours_to_first_escalation"], 42.0)

    def test_clean_counts(self):
        tickets, findings = parse(
            open(os.path.join(EXAMPLES, "clean.csv"),
                 encoding="utf-8").read())
        findings.extend(sed.audit(tickets))
        summary = sed.summarize(tickets, findings)
        self.assertEqual(summary["tickets"], 3)
        self.assertEqual(summary["findings"], 0)

    def test_warnings_only_counts(self):
        tickets, findings = parse(
            open(os.path.join(EXAMPLES, "warnings-only.csv"),
                 encoding="utf-8").read())
        findings.extend(sed.audit(tickets))
        summary = sed.summarize(tickets, findings)
        self.assertEqual(summary["tickets"], 2)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 2)


if __name__ == "__main__":
    unittest.main()
