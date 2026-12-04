from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

import yaml

from build_site import build


class PublishingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / 'learning'
        (self.source / 'content/entries').mkdir(parents=True)
        self.site = self.root / 'website'
        self.site.mkdir()
        shutil.copyfile(Path(__file__).resolve().parents[1] / 'index.html', self.site / 'index.html')

    def entry(self, slug='2026-12-03-first', status='published', body='## Details\n\nA real answer.', **metadata):
        path = self.source / 'content/entries' / slug / 'index.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = dict(title='First record', date='2026-12-03', module='orientation', type='concept',
                    status=status, summary='A short answer.')
        meta.update(metadata)
        path.write_text('---\n' + yaml.safe_dump(meta, allow_unicode=True) + '---\n\n' + body)
        return path

    def test_drafts_and_non_entries_never_get_pages(self):
        self.entry(status='draft', title='PRIVATE DRAFT')
        (self.source / 'content/templates').mkdir()
        (self.source / 'content/templates/index.md').write_text('not an article')
        self.assertEqual(build(self.source, self.site), 0)
        self.assertFalse((self.site / 'notes/2026-12-03-first').exists())
        for path in self.site.rglob('*.html'):
            self.assertNotIn('PRIVATE DRAFT', path.read_text())

    def test_pages_lists_modules_dates_and_stable_urls(self):
        path = self.entry()
        self.entry('2026-12-04-second', title='Second record', date='2026-12-04', module='rag')
        self.assertEqual(build(self.source, self.site), 2)
        index = (self.site / 'index.html').read_text()
        self.assertLess(index.index('Second record'), index.index('First record'))
        self.assertTrue((self.site / 'notes/modules/rag/index.html').is_file())
        article = self.site / 'notes/2026-12-03-first/index.html'
        html = article.read_text()
        self.assertIn('src="/theme.js"', html)
        self.assertIn('href="/styles.css"', html)
        self.assertIn('id="section-details"', html)
        self.assertIn('/blob/main/content/entries/2026-12-03-first/index.md', html)
        path.write_text(path.read_text().replace('First record', 'New title'))
        build(self.source, self.site)
        self.assertIn('New title', article.read_text())

    def test_markdown_relative_article_images_and_repository_links(self):
        self.entry('2026-12-04-second', title='Second record')
        path = self.entry(body='[Next](../2026-12-04-second/index.md#details)\n\n'
                          '[Map](../../../learning/map.md)\n\n![Diagram](assets/diagram.png)\n\n'
                          '| A | B |\n| --- | --- |\n| x | y |\n\n```python\nprint("ok")\n```')
        (path.parent / 'assets').mkdir()
        (path.parent / 'assets/diagram.png').write_bytes(b'fixture-image')
        (self.source / 'learning').mkdir()
        (self.source / 'learning/map.md').write_text('Map')
        build(self.source, self.site)
        html = (self.site / 'notes/2026-12-03-first/index.html').read_text()
        self.assertIn('href="/notes/2026-12-04-second/#section-details"', html)
        self.assertIn('/blob/main/learning/map.md', html)
        self.assertIn('src="/notes/2026-12-03-first/assets/diagram.png"', html)
        self.assertEqual((self.site / 'notes/2026-12-03-first/assets/diagram.png').read_bytes(), b'fixture-image')
        self.assertIn('<table>', html)
        self.assertIn('class="language-python"', html)

    def test_unpublish_removes_article_and_copied_images(self):
        path = self.entry(body='![Diagram](image.png)')
        (path.parent / 'image.png').write_bytes(b'fixture-image')
        build(self.source, self.site)
        path.write_text(path.read_text().replace('status: published', 'status: draft'))
        build(self.source, self.site)
        self.assertFalse((self.site / 'notes/2026-12-03-first').exists())
        self.assertFalse((self.site / 'notes/modules/orientation').exists())
        self.assertNotIn('First record', (self.site / 'index.html').read_text())

    def test_invalid_published_metadata_preserves_previous_build(self):
        self.entry()
        build(self.source, self.site)
        before = {p.relative_to(self.site): p.read_bytes() for p in self.site.rglob('*') if p.is_file()}
        self.entry('2026-12-04-invalid', summary='')
        with self.assertRaisesRegex(ValueError, 'nonempty summary'):
            build(self.source, self.site)
        after = {p.relative_to(self.site): p.read_bytes() for p in self.site.rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_links_to_drafts_broken_images_and_private_files_fail(self):
        self.entry('2026-12-04-draft', status='draft')
        (self.source / '.private').mkdir()
        (self.source / '.private/secret.txt').write_text('not publishable')
        for body in ['[Draft](../2026-12-04-draft/index.md)', '![Missing](missing.png)',
                     '[Private](../../../.private/secret.txt)', '[Outside](../../../../outside.md)']:
            with self.subTest(body=body):
                self.entry(body=body)
                with self.assertRaises(ValueError):
                    build(self.source, self.site)

    def test_html_and_metadata_are_escaped(self):
        self.entry(title='<script>title</script>', summary='<img src=x onerror=alert(1)>',
                   body='<script>alert(1)</script>\n\n[unsafe](javascript:alert(1))')
        build(self.source, self.site)
        html = (self.site / 'notes/2026-12-03-first/index.html').read_text()
        self.assertNotIn('<script>alert(1)</script>', html)
        self.assertNotIn('href="javascript:', html)
        self.assertIn('&lt;script&gt;title&lt;/script&gt;', html)
        self.assertIn('&lt;img src=x onerror=alert(1)&gt;', html)

    def test_duplicate_status_is_rejected(self):
        path = self.entry()
        path.write_text(path.read_text().replace('status: published', 'status: draft\nstatus: published'))
        with self.assertRaisesRegex(ValueError, 'duplicate metadata key'):
            build(self.source, self.site)

    def test_idempotent_build_does_not_create_extra_updates(self):
        self.entry()
        build(self.source, self.site)
        before = {p.relative_to(self.site): p.read_bytes() for p in self.site.rglob('*') if p.is_file()}
        build(self.source, self.site)
        after = {p.relative_to(self.site): p.read_bytes() for p in self.site.rglob('*') if p.is_file()}
        self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main()
