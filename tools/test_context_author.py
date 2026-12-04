"""Focused authoring checks run without publishing a context index."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from stratumkb.context_author import TYPES, check, main, schema, template
from stratumkb.context_knowledge import digest, inspect_reference


class AuthorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "context/knowledge").mkdir(parents=True)
        (self.root / "reference/cvars").mkdir(parents=True)
        (self.root / "reference/cvars/cvar-cache.tsv").write_text("")
        (self.root / "context/knowledge/taxonomy.json").write_text(json.dumps({
            "schema_version": 1, "domains": [{"id": "rendering", "label": "Rendering"}],
            "mechanisms": [{"id": "cvar", "label": "CVar"}]}))
        self.source = self.root / "research/note.txt"
        self.source.parent.mkdir()
        self.source.write_text("Unique evidence line\nOther line\n", encoding="utf-8")

    def record(self, name, value):
        path = self.root / "context/knowledge" / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path.relative_to(self.root).as_posix()

    def test_templates_are_unclaimed_drafts(self):
        for kind in ("capability", "evidence", "experiment", "finding", "question"):
            draft = template(self.root, kind, f"{kind}:sample")
            self.assertEqual(draft["id"], f"{kind}:sample")
            self.assertEqual(draft["summary"], "")
        self.assertEqual(template(self.root, "experiment", "experiment:sample")["result"], "")
        self.assertEqual(template(self.root, "finding", "finding:sample")["evidence"], [])

    def test_schema_command_without_index_and_feature_gate(self):
        for kind in (*TYPES, 'taxonomy'):
            output = StringIO()
            with redirect_stdout(output):
                main(self.root, ['schema', kind])
            result = json.loads(output.getvalue())
            self.assertEqual(result['$ref'], f'#/$defs/{kind}')
            self.assertEqual(set(result['$defs']) & {*TYPES, 'taxonomy'}, {kind})
            if kind != 'taxonomy':
                self.assertIn('scope', result['$defs'][kind]['required'])
            self.assertFalse(result['$defs'][kind]['additionalProperties'])
            self.assertIn('pin', result['$defs'])
        with self.assertRaisesRegex(ValueError, 'supported types'):
            schema(self.root, 'unsupported')
        (self.root / 'context/features.json').write_text(json.dumps({
            'schema_version': 1, 'switches': {'templates': False}}))
        with self.assertRaisesRegex(ValueError, 'Feature disabled: templates'):
            schema(self.root, 'finding')

    def test_reference_diagnostics(self):
        ref = {"path": "research/note.txt", "anchor": "Unique evidence line",
               "sha256": digest(self.source.read_bytes())}
        self.assertEqual(inspect_reference(self.root, ref, pinned=True, strict=True)[2], 1)
        self.source.write_text("Unique evidence line\nUnique evidence line\n")
        with self.assertRaisesRegex(ValueError, "ambiguous anchor.*2 matches"):
            inspect_reference(self.root, ref, pinned=True, strict=True)
        ref["anchor"] = "absent"
        with self.assertRaisesRegex(ValueError, "missing anchor.*0 matches"):
            inspect_reference(self.root, ref, pinned=True, strict=True)
        self.source.write_text("Unique evidence line\nChanged line\n")
        ref["anchor"] = "Unique evidence line"
        with self.assertRaisesRegex(ValueError, "stale sha256"):
            inspect_reference(self.root, ref, pinned=True, strict=True)

    def test_selected_record_and_linked_evidence(self):
        source_ref = {"path": "research/note.txt", "anchor": "Unique evidence line",
                      "sha256": digest(self.source.read_bytes())}
        observation = {**template(self.root, "evidence", "evidence:sample"), "title": "Observation",
                       "summary": "A scoped static claim", "scope": "Fixture only", "mode": "static",
                       "sources": [source_ref]}
        evidence_path = self.record("observation.json", observation)
        finding = {**template(self.root, "finding", "finding:sample"), "title": "Finding",
                   "summary": "A scoped static claim", "scope": "Fixture only",
                   "claim": "A scoped static claim", "validation": "supported",
                   "evidence": ["evidence:sample"]}
        finding_path = self.record("finding.json", finding)
        self.assertEqual(check(self.root, [finding_path]), (1, 1, 0))
        self.assertEqual(check(self.root, [evidence_path]), (1, 0, 1))
        finding["claim"] = "Unsupported promotion"
        self.record("finding.json", finding)
        with self.assertRaisesRegex(ValueError, "invalid promotion"):
            check(self.root, [finding_path])

    def test_selected_diagnostics_without_publication(self):
        ref = {"path": "research/note.txt", "anchor": "Unique evidence line",
               "sha256": digest(self.source.read_bytes())}
        observation = {**template(self.root, "evidence", "evidence:sample"), "title": "Observation",
                       "summary": "Fixture result", "scope": "Fixture only", "mode": "static",
                       "sources": [ref]}
        path = self.record("observation.json", observation)
        self.assertEqual(check(self.root, [path]), (1, 0, 1))
        self.source.write_text("Unique evidence line\nChanged\n")
        with self.assertRaisesRegex(ValueError, r"observation.json sources\[1\]: stale sha256"):
            check(self.root, [path])
        observation.pop("scope")
        self.record("observation.json", observation)
        with self.assertRaisesRegex(ValueError, "observation.json: expected fields.*missing: scope"):
            check(self.root, [path])


if __name__ == "__main__":
    unittest.main()
