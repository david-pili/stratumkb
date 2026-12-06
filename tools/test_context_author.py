"""Focused authoring checks run without publishing a context index."""

import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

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

    def test_cvar_reference_cli_uses_unique_original_field(self):
        name = 'r.TSR.History.ScreenPercentage'
        cache = self.root / 'reference/cvars/cvar-cache.tsv'
        cache.write_bytes(('\ufeff# Cache\r\n' + name + '\tD\t100\tUnique history help\\nSecond sentence\r\n'
                           + name + '.Other\tD\t0\tSee ' + name + ' and ' + name + '\r\n').encode())
        output, errors = StringIO(), StringIO()
        with patch.dict('os.environ', STRATUMKB_PROFILE='unreal-engine'):
            with redirect_stdout(output), redirect_stderr(errors):
                main(self.root, ['ref', '--cvar', name])
            reference = json.loads(output.getvalue())
            self.assertEqual(reference['anchor'], r'Unique history help\nSecond sentence')
            self.assertEqual(reference['sha256'], digest(cache.read_bytes()))
            self.assertEqual(inspect_reference(self.root, reference, pinned=True, strict=True)[2], 2)
            observation = {**template(self.root, 'evidence', 'evidence:cvar'),
                           'title': 'CVar observation', 'summary': 'Cached help', 'scope': 'Fixture only',
                           'mode': 'static', 'sources': [reference]}
            record = self.record('cvar.json', observation)
            self.assertEqual(check(self.root, [record]), (1, 0, 1))
            output = StringIO()
            with redirect_stdout(output), redirect_stderr(StringIO()):
                main(self.root, ['ref', '--cvar', name, '--unpinned'])
            self.assertEqual(json.loads(output.getvalue()),
                             {key: value for key, value in reference.items() if key != 'sha256'})
        self.assertIn('Resolved line 2.', errors.getvalue())

    def test_cvar_reference_exact_names_and_ambiguous_fields(self):
        from stratumkb.context_unreal_engine import cvar_reference
        cache = self.root / 'reference/cvars/cvar-cache.tsv'
        cache.write_text('r.Test\tD\t1\tUnique help\n')
        reference, line = cvar_reference(self.root, 'r.Test')
        self.assertEqual((reference['anchor'], line), ('r.Test', 1))
        for name in ('r.test', 'r.Missing'):
            with self.assertRaisesRegex(ValueError, 'unknown exact CVar'):
                cvar_reference(self.root, name)
        cache.write_text('r.Test\tD\t1\tHelp\nr.Test\tD\t2\tOther help\n')
        with self.assertRaisesRegex(ValueError, 'duplicate exact CVar'):
            cvar_reference(self.root, 'r.Test')
        cache.write_text('# r.Test D 1 Help\nr.Test\tD\t1\tHelp\n')
        with self.assertRaisesRegex(ValueError, 'no unique printable literal field'):
            cvar_reference(self.root, 'r.Test')
        cache.write_text('r.Test\tmalformed\n')
        with self.assertRaisesRegex(ValueError, 'Malformed cache row'):
            cvar_reference(self.root, 'r.Test')
        cache.write_text(r'r.Test.\\Name' + '\tD\t1\tEscaped name help\n')
        reference, line = cvar_reference(self.root, r'r.Test.\Name')
        self.assertEqual(reference['anchor'], r'r.Test.\\Name')

    def test_cvar_reference_rechecks_bytes(self):
        from stratumkb import context_unreal_engine as unreal
        cache = self.root / unreal.CVAR_CACHE
        cache.write_text('r.Test\tD\t1\tHelp\n')
        original_read = unreal.read_text

        def change_after_read(path, limit):
            result = original_read(path, limit)
            cache.write_text('r.Test\tD\t2\tHelp\n')
            return result

        with patch.object(unreal, 'read_text', side_effect=change_after_read):
            with self.assertRaisesRegex(ValueError, 'stale sha256'):
                unreal.cvar_reference(self.root, 'r.Test')

    def test_cvar_reference_cli_gates_and_arguments_before_source_access(self):
        (self.root / 'reference/cvars/cvar-cache.tsv').unlink()
        with patch.dict('os.environ', STRATUMKB_PROFILE='engineering'):
            with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit):
                main(self.root, ['ref', '--cvar', 'r.Test'])
            self.assertIn('requires the unreal-engine profile', errors.getvalue())
        with patch.dict('os.environ', STRATUMKB_PROFILE='unreal-engine'):
            for switch in ('references', 'cvar_lookup', 'authoring', 'domain'):
                (self.root / 'context/features.json').write_text(json.dumps({
                    'schema_version': 1, 'switches': {switch: False}}))
                with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit):
                    main(self.root, ['ref', '--cvar', 'r.Test'])
                self.assertIn('Feature disabled:', errors.getvalue())
        for args in (['ref'], ['ref', 'path'], ['ref', 'path', 'anchor', '--cvar', 'r.Test']):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(self.root, args)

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

    def test_ref_supports_cpp_suffixes_and_rejects_unsupported_suffix_with_diagnostics(self):
        for suffix, line in (
            (".hpp", "struct CvarStore {};\n"),
            (".cpp", "void ipcRoot() {}\n"),
            (".h", "int fsr_header_decl();\n"),
            (".cc", "int fsr_impl() { return 1; }\n"),
        ):
            target = self.root / "research" / f"sample{suffix}"
            target.write_text(f"// header\n{line}", encoding="utf-8")
            rel = target.relative_to(self.root).as_posix()
            anchor = line.strip()
            with self.subTest(suffix=suffix):
                pinned_out, pinned_err = StringIO(), StringIO()
                with redirect_stdout(pinned_out), redirect_stderr(pinned_err):
                    main(self.root, ["ref", rel, anchor])
                pinned_ref = json.loads(pinned_out.getvalue())
                self.assertEqual(pinned_ref, {"path": rel, "anchor": anchor, "sha256": digest(target.read_bytes())})
                self.assertIn("Resolved line 2.", pinned_err.getvalue())

                unpinned_out, unpinned_err = StringIO(), StringIO()
                with redirect_stdout(unpinned_out), redirect_stderr(unpinned_err):
                    main(self.root, ["ref", "--unpinned", rel, anchor])
                unpinned_ref = json.loads(unpinned_out.getvalue())
                self.assertEqual(unpinned_ref, {"path": rel, "anchor": anchor})
                self.assertIn("Resolved line 2.", unpinned_err.getvalue())

        for filename, expected_suffix in (("shot.png", ".png"), ("helper.dll", ".dll"), ("README", "(none)")):
            bad = self.root / "research" / filename
            bad.write_text("unique anchor\n", encoding="utf-8")
            rel = bad.relative_to(self.root).as_posix()
            for flags in ([], ["--unpinned"]):
                with self.subTest(filename=filename, flags=flags):
                    errors = StringIO()
                    with redirect_stderr(errors), self.assertRaises(SystemExit):
                        main(self.root, ["ref", *flags, rel, "unique anchor"])
                    message = errors.getvalue()
                    self.assertIn(f"unsupported citation suffix '{expected_suffix}'", message)
                    self.assertIn(rel, message)
                    self.assertIn(".hpp", message)
                    self.assertIn(".cpp", message)

    def test_ref_help_documents_allowed_suffixes_and_size_limit(self):
        output = StringIO()
        with redirect_stdout(output), self.assertRaises(SystemExit) as caught:
            main(self.root, ["ref", "--help"])
        self.assertEqual(caught.exception.code, 0)
        help_text = output.getvalue()
        for expected in (".cc", ".cpp", ".h", ".hpp", ".lua", "2 MiB", "--unpinned"):
            self.assertIn(expected, help_text)


if __name__ == "__main__":
    unittest.main()
