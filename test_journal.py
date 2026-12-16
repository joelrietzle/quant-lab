import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from journal import Store
from research import ingest, line_engine, records, replay_at, snapshot


class Timeline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "session.sqlite"
        self.rows = records()

    def test_amendment_never_rewrites_history(self):
        with Store(self.path, 0, True) as s:
            ingest(s, self.rows[:4])
            before = snapshot(s, 36)
            ingest(s, self.rows[4:])
            after = snapshot(s, 51)
            self.assertEqual(before, snapshot(s, 36))
            self.assertEqual(before["events"][1]["state"], "CHECKED")
            self.assertEqual(after["events"][1]["state"], "SUPERSEDED")
            self.assertEqual(after["events"][-1]["state"], "HOLD")
            self.assertNotIn("remaining", after["events"][-1])

    def test_late_arrival_and_boundary(self):
        with Store(self.path, 0, True) as s:
            ingest(s, self.rows)
            self.assertEqual(len(s.as_of(8)), 0)
            self.assertEqual(len(s.as_of(27)), 2)
            self.assertEqual(s.as_of(28)[-1]["id"], "C1")

    def test_rerun_is_idempotent(self):
        a = replay_at(self.path, 60)
        self.assertEqual(a, replay_at(self.path, 60))
        with Store(self.path, 60) as s:
            self.assertEqual(s.n, 7)

    def test_reversal_and_reliability_hold(self):
        results = json.loads(replay_at(self.path, 36))["events"]
        self.assertEqual(results[2]["reported_bp"], 909)
        self.assertEqual(results[2]["excluding_milestone_bp"], -909)
        self.assertTrue(results[2]["reversal"])
        self.assertEqual(results[3]["cue"], "RELIABILITY_HOLD")

    def test_wrong_issuer_rolls_back_whole_batch(self):
        with self.assertRaisesRegex(ValueError, "unmatched amendment"):
            with Store(self.path, 0, True) as s:
                ingest(s, [*self.rows[:4], self.rows[4] | {"issuer": "OTHER"}])
        with Store(self.path, 60) as s:
            self.assertEqual(s.as_of(60), [])

    def test_colliding_event_id(self):
        with Store(self.path, 0, True) as s:
            ingest(s, self.rows)
            with self.assertRaisesRegex(ValueError, "immutable"):
                ingest(s, [self.rows[0] | {"actual": 999}])

    def test_clock_and_schema(self):
        with Store(self.path, 0, True) as s:
            for change in (
                {"received": 2},
                {"actual": True},
                {"unexpected": 1},
                {"id": "A|1"},
            ):
                with self.assertRaises(ValueError):
                    ingest(s, [self.rows[0] | change])
            with self.assertRaisesRegex(ValueError, "reversal"):
                ingest(s, self.rows[1::-1])

    def test_no_sql_edits(self):
        with Store(self.path, 0, True) as s:
            for op in ("delete from events", "update events set t=9"):
                with self.assertRaises(sqlite3.IntegrityError):
                    s.c.execute(op)

    def test_tampering_detected_even_without_trigger(self):
        replay_at(self.path, 60)
        with sqlite3.connect(self.path) as db:
            db.executescript(
                "drop trigger no_update; update events set t=10 where id='A1';"
            )
        db.close()
        with self.assertRaisesRegex(ValueError, "broken journal"):
            Store(self.path, 60)

    def test_stale_anchor_not_silently_accepted(self):
        with Store(self.path, 0, True) as s:
            previous = s.seal.read_bytes()
            ingest(s, self.rows)
            s.seal.write_bytes(previous)
        with self.assertRaisesRegex(ValueError, "stale"):
            Store(self.path, 60)

    def test_bad_rows_do_not_crash_the_stream(self):
        for tool in ("filing", "claims"):
            self.assertEqual(line_engine(tool, "malformed"), "HOLD")

    def test_standalone_html(self):
        html = replay_at(self.path, 60, html=True)
        self.assertEqual(html.count("<article "), 4)
        self.assertIn("Superseded by B2", html)
        self.assertNotIn("https://", html)

    def test_bad_batch_is_not_visible_inside_open_session(self):
        with Store(self.path, 0, True) as s:
            ingest(s, self.rows[:1])
            previous = s.tip
            with self.assertRaisesRegex(ValueError, "unmatched amendment"):
                ingest(s, [self.rows[1], self.rows[4] | {"issuer": "OTHER"}])
            self.assertEqual(s.tip, previous)
            self.assertEqual(s.as_of(60), self.rows[:1])
            self.assertNotIn("B1", s.rows)
            ingest(s, self.rows[1:])
            self.assertEqual(s.as_of(60), self.rows)

    def test_no_out_of_bounds_cutoff(self):
        with Store(self.path, 0, True) as s:
            for cutoff in (-1, True, 2**63):
                with self.assertRaisesRegex(ValueError, "cutoff"):
                    s.as_of(cutoff)
