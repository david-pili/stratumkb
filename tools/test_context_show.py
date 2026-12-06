"""Unit tests for stratum show full/max-bytes output and prefix-agnostic ID suggestions."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from stratumkb import context_features as features
from stratumkb import context_knowledge as knowledge
from stratumkb.context_paths import checkout_environment


class ShowOutputAndSuggestionsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = checkout_environment(None)
        self.env_patch = patch.dict(os.environ, self.env, clear=True)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def put(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def set_policy(self, switches):
        self.put(features.POLICY, json.dumps({"schema_version": 1, "switches": switches}))

    def build_fixture_catalog(self, source_count=60):
        self.put(
            "context/knowledge/taxonomy.json",
            json.dumps({
                "schema_version": 1,
                "domains": [{"id": "rendering", "label": "Rendering"}],
                "mechanisms": [{"id": "overlay", "label": "Overlay"}],
            }),
        )
        source_lines = [
            f"void overlay_rendering_cleanup_anchor_{i:02d}_implementation() {{ return; }}\n"
            for i in range(source_count)
        ]
        src = self.put("docs/large_source.cpp", "".join(source_lines))
        sha = knowledge.digest(src.read_bytes())

        ev_long = {
            "schema_version": 1,
            "id": "evidence:post-06-cleanup",
            "kind": "observation",
            "mode": "static",
            "title": "Large cleanup evidence with many sources",
            "summary": "Covers all 60 anchored C++ helpers across the overlay cleanup.",
            "scope": "Synthetic C++ fixture.",
            "sources": [
                {
                    "path": "docs/large_source.cpp",
                    "anchor": f"void overlay_rendering_cleanup_anchor_{i:02d}_implementation()",
                    "sha256": sha,
                }
                for i in range(source_count)
            ],
        }
        ev_only = {
            "schema_version": 1,
            "id": "evidence:history-only",
            "kind": "observation",
            "mode": "static",
            "title": "History only observation",
            "summary": "Only exists as evidence.",
            "scope": "Synthetic fixture.",
            "sources": [
                {
                    "path": "docs/large_source.cpp",
                    "anchor": "void overlay_rendering_cleanup_anchor_00_implementation()",
                    "sha256": sha,
                }
            ],
        }
        cap_shared = {
            "schema_version": 1,
            "id": "capability:post-06-cleanup",
            "title": "Post 06 cleanup capability",
            "summary": "Capability sharing a slug with evidence:post-06-cleanup.",
            "scope": "Synthetic fixture.",
            "domains": ["rendering"],
            "mechanisms": ["overlay"],
            "aliases": ["post cleanup"],
            "validation": "static_observed",
            "evidence": [{"id": "evidence:post-06-cleanup", "role": "support"}],
        }
        exp = {
            "schema_version": 1,
            "id": "experiment:overlay-probe",
            "title": "Overlay probe",
            "summary": "Experimental check.",
            "scope": "Synthetic fixture.",
            "claim": "Overlay renders cleanly.",
            "target": "FixtureTarget",
            "build": "build-1",
            "procedure": ["Step 1"],
            "conditions": ["cond-a"],
            "result": "Observed clean frame.",
            "outcome": "positive",
            "originals": [
                {
                    "path": "docs/large_source.cpp",
                    "anchor": "void overlay_rendering_cleanup_anchor_01_implementation()",
                    "sha256": sha,
                }
            ],
        }
        records = [
            ("ev_long", ev_long),
            ("ev_only", ev_only),
            ("cap_shared", cap_shared),
            ("exp", exp),
        ]
        for name, item in records:
            self.put(f"context/knowledge/{name}.json", json.dumps(item))

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        knowledge.build_catalog(self.root, db, {})
        return db

    def test_capped_output_default_unlimited_and_custom_limits(self):
        blocks = [f"entry-{i:02d}: " + ("x" * 180) for i in range(25)]

        default_out = knowledge.capped_output(blocks)
        self.assertLessEqual(len((default_out + "\n").encode("utf-8")), knowledge.OUTPUT_LIMIT)
        self.assertIn("Some entries omitted to fit the 2,500-byte limit.", default_out)
        self.assertEqual(default_out, knowledge.capped_output(blocks, max_bytes=knowledge.OUTPUT_LIMIT))

        full_out = knowledge.capped_output(blocks, max_bytes=None)
        self.assertGreater(len((full_out + "\n").encode("utf-8")), knowledge.OUTPUT_LIMIT)
        self.assertNotIn("Some entries omitted", full_out)
        for block in blocks:
            self.assertIn(block, full_out)

        for limit in (256, 600, 4096, 32768):
            out = knowledge.capped_output(blocks, max_bytes=limit)
            self.assertLessEqual(len((out + "\n").encode("utf-8")), limit)
            if limit < len((full_out + "\n").encode("utf-8")):
                self.assertIn(f"Some entries omitted to fit the {limit:,}-byte limit.", out)
            else:
                self.assertNotIn("Some entries omitted", out)

        multibyte = [f"block-{i}: " + ("雪" * 40) for i in range(10)]
        out_mb = knowledge.capped_output(multibyte, max_bytes=300)
        self.assertLessEqual(len((out_mb + "\n").encode("utf-8")), 300)
        self.assertIn("Some entries omitted to fit the 300-byte limit.", out_mb)

        for bad in (0, 255, -1, True, "256"):
            with self.assertRaises(ValueError):
                knowledge.capped_output(["hello"], max_bytes=bad)

    def test_query_show_full_and_max_bytes_and_conflicts(self):
        db = self.build_fixture_catalog(source_count=60)

        default_out = knowledge.query(self.root, db, "show", "evidence:post-06-cleanup", 3)
        self.assertLessEqual(len((default_out + "\n").encode("utf-8")), knowledge.OUTPUT_LIMIT)
        self.assertIn("Some entries omitted to fit the 2,500-byte limit.", default_out)
        self.assertNotIn("overlay_rendering_cleanup_anchor_59_implementation()", default_out)

        full_out = knowledge.query(self.root, db, "show", "evidence:post-06-cleanup", 3, max_bytes=None)
        self.assertGreater(len((full_out + "\n").encode("utf-8")), knowledge.OUTPUT_LIMIT)
        self.assertNotIn("Some entries omitted", full_out)
        for i in range(60):
            self.assertIn(f"overlay_rendering_cleanup_anchor_{i:02d}_implementation()", full_out)

        large_cap_out = knowledge.query(self.root, db, "show", "evidence:post-06-cleanup", 3, max_bytes=32768)
        self.assertLessEqual(len((large_cap_out + "\n").encode("utf-8")), 32768)
        self.assertNotIn("Some entries omitted", large_cap_out)
        self.assertIn("overlay_rendering_cleanup_anchor_59_implementation()", large_cap_out)

        tight_cap_out = knowledge.query(self.root, db, "show", "evidence:post-06-cleanup", 3, max_bytes=400)
        self.assertLessEqual(len((tight_cap_out + "\n").encode("utf-8")), 400)
        self.assertIn("Some entries omitted to fit the 400-byte limit.", tight_cap_out)

        for kwargs in (
            {"sources": True, "max_bytes": None},
            {"sources": True, "max_bytes": 4096},
            {"sources": True, "max_bytes": 256},
            {"source": 1, "max_bytes": None},
            {"source": 1, "max_bytes": 4096},
        ):
            with self.assertRaisesRegex(ValueError, "Conflicting output cap selectors."):
                knowledge.query(self.root, db, "show", "evidence:post-06-cleanup", 3, **kwargs)

        # Default max_bytes=OUTPUT_LIMIT with sources/source does not conflict.
        expanded = knowledge.query(
            self.root, db, "show", "evidence:post-06-cleanup", 3, source=1, max_bytes=knowledge.OUTPUT_LIMIT
        )
        self.assertIn("overlay_rendering_cleanup_anchor_00_implementation()", expanded)

        for bad in (100, True):
            with self.assertRaises(ValueError):
                knowledge.query(self.root, db, "show", "capability:post-06-cleanup", 3, max_bytes=bad)

    def test_stale_taxonomy_respects_max_bytes_during_show(self):
        db = self.build_fixture_catalog(source_count=2)
        tax = self.root / "context/knowledge/taxonomy.json"
        tax.write_text(tax.read_text(encoding="utf-8") + "\n", encoding="utf-8")

        full_stale = knowledge.query(self.root, db, "show", "capability:post-06-cleanup", 3, max_bytes=None)
        self.assertIn("taxonomy: Catalog input changed", full_stale)
        self.assertNotIn("Some entries omitted", full_stale)

        tight_stale = knowledge.query(self.root, db, "show", "capability:post-06-cleanup", 3, max_bytes=256)
        self.assertLessEqual(len((tight_stale + "\n").encode("utf-8")), 256)

    def test_suggest_record_ids_unit(self):
        rows = {
            "taxonomy": ("t", "s", {}),
            "capability:alpha-beta": ("a", "s", {}),
            "evidence:alpha-beta": ("b", "s", {}),
            "finding:alpha-beta": ("c", "s", {}),
            "evidence:only-ev": ("d", "s", {}),
            "experiment:exp-one": ("e", "s", {}),
            "question:open-q": ("f", "s", {}),
        }
        self.assertEqual(
            knowledge.suggest_record_ids("alpha-beta", rows, include_history=True),
            ["capability:alpha-beta", "evidence:alpha-beta", "finding:alpha-beta"],
        )
        self.assertEqual(
            knowledge.suggest_record_ids("alpha-beta", rows, include_history=False),
            ["capability:alpha-beta"],
        )
        self.assertEqual(
            knowledge.suggest_record_ids("  QUESTION:ALPHA-BETA ", rows, include_history=True),
            ["capability:alpha-beta", "evidence:alpha-beta", "finding:alpha-beta"],
        )
        self.assertEqual(
            knowledge.suggest_record_ids("only-ev", rows, include_history=True),
            ["evidence:only-ev"],
        )
        self.assertEqual(
            knowledge.suggest_record_ids("only-ev", rows, include_history=False),
            [],
        )
        self.assertEqual(
            knowledge.suggest_record_ids("capability:exp-one", rows, include_history=False),
            [],
        )
        self.assertEqual(
            knowledge.suggest_record_ids("taxonomy", rows, include_history=True),
            [],
        )
        for empty in ("", "   ", ":", "evidence:", "capability:   "):
            self.assertEqual(knowledge.suggest_record_ids(empty, rows, include_history=True), [])

    def test_query_show_prefix_agnostic_suggestions_and_history_policy(self):
        db = self.build_fixture_catalog(source_count=2)

        # Bare slug matching both capability and evidence (history enabled)
        out = knowledge.query(self.root, db, "show", "post-06-cleanup", 3)
        self.assertIn(
            "Unknown record ID 'post-06-cleanup'. Did you mean capability:post-06-cleanup, "
            "evidence:post-06-cleanup? Use goal to find stable catalog IDs.",
            out,
        )

        # Bare slug matching only evidence (history enabled)
        out_ev = knowledge.query(self.root, db, "show", "history-only", 3)
        self.assertIn(
            "Unknown record ID 'history-only'. Did you mean evidence:history-only? "
            "Use goal to find stable catalog IDs.",
            out_ev,
        )

        # Wrong prefix (finding: when experiment: exists)
        out_exp = knowledge.query(self.root, db, "show", "finding:overlay-probe", 3)
        self.assertIn(
            "Unknown record ID 'finding:overlay-probe'. Did you mean experiment:overlay-probe? "
            "Use goal to find stable catalog IDs.",
            out_exp,
        )

        # Unknown slug preserves exact existing message
        out_miss = knowledge.query(self.root, db, "show", "no-such-slug", 3)
        self.assertIn("Unknown record ID. Use goal to find stable catalog IDs.", out_miss)
        self.assertNotIn("Did you mean", out_miss)

        # taxonomy preserves exact existing message when no record has slug taxonomy
        out_tax = knowledge.query(self.root, db, "show", "taxonomy", 3)
        self.assertIn("Unknown record ID. Use goal to find stable catalog IDs.", out_tax)
        self.assertNotIn("Did you mean", out_tax)

        # Unknown evidence ID with expansion still respects budget
        out_exp_miss = knowledge.query(
            self.root, db, "show", "evidence:post-06-cleanup-missing", 3, sources=True, budget=256
        )
        self.assertLessEqual(len((out_exp_miss + "\n").encode("utf-8")), 256)
        self.assertIn(knowledge.COVERAGE, out_exp_miss)

        # With research_history disabled: NEVER suggest history IDs
        self.set_policy({"research_history": False})
        out_no_hist_shared = knowledge.query(self.root, db, "show", "post-06-cleanup", 3)
        self.assertIn(
            "Unknown record ID 'post-06-cleanup'. Did you mean capability:post-06-cleanup? "
            "Use goal to find stable catalog IDs.",
            out_no_hist_shared,
        )
        self.assertNotIn("evidence:post-06-cleanup", out_no_hist_shared)

        for target in ("history-only", "capability:history-only", "overlay-probe", "capability:overlay-probe"):
            out_no_hist = knowledge.query(self.root, db, "show", target, 3)
            self.assertIn("Unknown record ID. Use goal to find stable catalog IDs.", out_no_hist)
            self.assertNotIn("Did you mean", out_no_hist)
            self.assertNotIn("evidence:", out_no_hist)
            self.assertNotIn("experiment:", out_no_hist)


if __name__ == "__main__":
    unittest.main()
