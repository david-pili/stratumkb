"""Static reference generation, freshness and publication regression checks."""

import ast
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import context_tooldocs as docs


SOURCE = '''"""An unsafe-to-import fixture module."""
raise RuntimeError("must never execute")

@unknown_decorator
def _outer(value: "MissingType" = dangerous(), /, *, enabled=True) -> str:
    """Resolve a portable fixture input without running the module."""
    if enabled:
        async def inner(*values, **options):
            """Yield nested asynchronous results."""
            return values
    return str(value)

class Worker(Base, metaclass=Meta):
    """Represent a documented fixture worker."""
    @staticmethod
    def run(value="```", *, mode: str = "safe"):
        """Return a fixture value."""
        return value
'''


class ToolDocumentation(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'checkout'
        (self.root / 'tools').mkdir(parents=True)
        self.source = self.root / 'tools/example.py'
        self.source.write_text(SOURCE, encoding='utf-8')

    def test_complete_static_reference(self):
        (self.root / 'tools/test_broken.py').write_text('not valid python !')
        (self.root / 'tools/fixtures').mkdir()
        (self.root / 'tools/fixtures/excluded.py').write_text('not valid python !')
        output = docs.generate(self.root)
        text = output.read_text(encoding='utf-8')
        self.assertIn('An unsafe-to-import fixture module.', text)
        self.assertIn('### _outer.inner', text)
        self.assertIn('async def inner(*values, **options)', text)
        self.assertIn('class Worker(Base, metaclass=Meta)', text)
        self.assertIn('### Worker.run', text)
        self.assertIn("def _outer(value: 'MissingType'=dangerous(), /, *, enabled=True) -> str", text)
        # A string default containing a Markdown fence must not close its code block.
        self.assertIn('````python\ndef run(', text)
        self.assertNotIn('test_broken', text)
        self.assertNotIn('excluded.py', text)
        self.assertIn(hashlib.sha256(self.source.read_bytes()).hexdigest(), text)
        tree = ast.parse(SOURCE)
        for name, node in docs.definitions(tree):
            self.assertIn(f'### {name}\n', text)
            self.assertIn(f'[tools/example.py:{node.lineno}](../tools/example.py#L{node.lineno})', text)
        self.assertNotIn(str(self.root), text)

    def test_determinism_relocation_and_sorted_modules(self):
        (self.root / 'tools/aaa.py').write_text('"""Earlier module."""\n')
        (self.root / 'tools/zzz.py').write_text('"""Later module."""\n')
        before = docs.render(self.root)
        relocated = self.root.parent / 'relocated'
        shutil.copytree(self.root, relocated)
        self.assertEqual(before, docs.render(relocated))
        self.assertEqual(before, docs.render(self.root))
        self.assertLess(before.index(b'## tools/aaa.py'), before.index(b'## tools/example.py'))
        self.assertLess(before.index(b'## tools/example.py'), before.index(b'## tools/zzz.py'))

    def test_check_is_read_only_and_detects_all_source_changes(self):
        with self.assertRaisesRegex(ValueError, 'Missing context/tooling-reference.md'):
            docs.generate(self.root, check=True)
        self.assertFalse((self.root / 'context').exists())
        output = docs.generate(self.root)
        previous = output.read_bytes()
        mtime = output.stat().st_mtime_ns
        with patch.object(docs.tempfile, 'NamedTemporaryFile', side_effect=AssertionError('must not write')):
            self.assertEqual(docs.generate(self.root, check=True), output)
        self.assertEqual(output.stat().st_mtime_ns, mtime)
        output.write_bytes(previous + b'\nManually changed output\n')
        with self.assertRaisesRegex(ValueError, 'STALE'):
            docs.generate(self.root, check=True)
        docs.generate(self.root)
        # An implementation-only change must still invalidate the byte identity.
        self.source.write_text(SOURCE.replace('return str(value)', 'return repr(value)'))
        with self.assertRaisesRegex(ValueError, 'STALE'):
            docs.generate(self.root, check=True)
        self.assertEqual(output.read_bytes(), previous)
        docs.generate(self.root)
        (self.root / 'tools/new.py').write_text('"""New module."""\n')
        with self.assertRaisesRegex(ValueError, 'STALE'):
            docs.generate(self.root, check=True)
        docs.generate(self.root)
        (self.root / 'tools/new.py').unlink()
        with self.assertRaisesRegex(ValueError, 'STALE'):
            docs.generate(self.root, check=True)

    def test_missing_docs_report_locations_and_preserve_output(self):
        output = docs.generate(self.root)
        previous = output.read_bytes()
        self.source.write_text('class Missing:\n    def method(self):\n        if True:\n            def inner():\n                pass\n')
        with self.assertRaises(ValueError) as caught:
            docs.generate(self.root)
        message = str(caught.exception)
        self.assertIn('tools/example.py:1: missing module docstring', message)
        self.assertIn('tools/example.py:1: missing docstring for Missing', message)
        self.assertIn('tools/example.py:2: missing docstring for Missing.method', message)
        self.assertIn('tools/example.py:4: missing docstring for Missing.method.inner', message)
        self.assertEqual(output.read_bytes(), previous)
        self.source.write_text('"""Module."""\ndef empty():\n    """   """\n    pass\n')
        with self.assertRaisesRegex(ValueError, 'missing docstring for empty'):
            docs.generate(self.root, check=True)

    def test_syntax_error_and_replace_failure_preserve_output(self):
        output = docs.generate(self.root)
        previous = output.read_bytes()
        self.source.write_text('def broken(:\n')
        with self.assertRaisesRegex(ValueError, 'tools/example.py:1:'):
            docs.generate(self.root)
        self.assertEqual(output.read_bytes(), previous)
        self.source.write_text(SOURCE)
        with patch.object(Path, 'replace', side_effect=OSError('replacement denied')):
            with self.assertRaisesRegex(OSError, 'replacement denied'):
                docs.generate(self.root)
        self.assertEqual(output.read_bytes(), previous)
        self.assertEqual(sorted(p.name for p in output.parent.iterdir()), ['tooling-reference.md'])

    def test_cli_success_and_nonzero_failure(self):
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(docs, 'ROOT', self.root), patch('sys.argv', ['context_tooldocs.py']):
            with redirect_stdout(output):
                docs.main()
        self.assertIn('Generated: context/tooling-reference.md', output.getvalue())
        with patch.object(docs, 'ROOT', self.root), patch('sys.argv', ['context_tooldocs.py', '--check']):
            with redirect_stdout(output):
                docs.main()
            self.assertIn('Fresh: context/tooling-reference.md', output.getvalue())
            self.source.write_text(SOURCE + '\n# Changed bytes\n')
            with redirect_stderr(errors), self.assertRaises(SystemExit) as caught:
                docs.main()
        self.assertEqual(caught.exception.code, 1)
        self.assertIn('STALE', errors.getvalue())

    def test_symlinked_sources_are_rejected(self):
        (self.root / 'tools/alias.py').symlink_to(self.source)
        with self.assertRaisesRegex(ValueError, 'tools/alias.py: symlinked tools'):
            docs.generate(self.root)
        self.assertFalse((self.root / 'context').exists())

    def test_production_documentation_coverage(self):
        # Keep coverage enforced by normal CI without generating a local artifact.
        reference = docs.render(docs.ROOT)
        self.assertIn(b'## tools/context_tooldocs.py', reference)
        self.assertIn(b'### SourceCheck.status', reference)

    @unittest.skipUnless(hasattr(ast, 'TypeVar'), 'type parameters require Python 3.12+')
    def test_type_parameter_signatures(self):
        tree = ast.parse('class Box[T]:\n    pass\nasync def select[T](value: T) -> T:\n    pass\n')
        self.assertEqual(docs.signature(tree.body[0]), 'class Box[T]')
        self.assertEqual(docs.signature(tree.body[1]), 'async def select[T](value: T) -> T')


if __name__ == '__main__':
    unittest.main()
