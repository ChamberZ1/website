"""Static checks on the built site. Run `npm run build` first, then:
python3 -m unittest discover -s tests
"""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1] / 'dist'


def resolve(page, url_path):
    """Map a link to a built file the way Cloudflare Pages does."""
    if not url_path:
        return page
    base = ROOT if url_path.startswith('/') else page.parent
    target = base / url_path.lstrip('/')
    if target == ROOT or url_path.endswith('/'):
        return target / 'index.html'
    return target if target.suffix else target.with_suffix('.html')


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class SiteTests(unittest.TestCase):
    def test_site_is_built(self):
        for name in ('index', 'cyber', 'photography', 'services', '404'):
            self.assertTrue((ROOT / f'{name}.html').is_file(), f'{name}.html missing; run npm run build')

    def test_local_resources_and_fragments(self):
        for path in ROOT.rglob('*.html'):
            page = Page(path)
            ids = [attrs['id'] for _, attrs in page.tags if 'id' in attrs]
            self.assertEqual(len(ids), len(set(ids)), path.name)
            for tag, attrs in page.tags:
                for name in ('href', 'src', 'data-full'):
                    value = attrs.get(name)
                    if not value:
                        continue
                    url = urlsplit(value)
                    if url.scheme or url.netloc:
                        continue
                    target = resolve(path, url.path)
                    self.assertTrue(target.is_file(), f'{path.name}: missing {value}')
                    if url.fragment and target.suffix == '.html':
                        self.assertTrue(any(a.get('id') == url.fragment for _, a in Page(target).tags))
                if 'data-window' in attrs:
                    self.assertIn(attrs['data-window'], ids)
                for name in ('aria-controls', 'aria-labelledby', 'aria-describedby'):
                    for reference in attrs.get(name, '').split():
                        self.assertIn(reference, ids, f'{path.name}: {name} references missing #{reference}')
                if 'data-full' in attrs:
                    self.assertGreater(int(attrs['width']), 0)
                    self.assertGreater(int(attrs['height']), 0)

    def test_security_and_accessibility_contracts(self):
        for path in ROOT.rglob('*.html'):
            page = Page(path)
            for tag, attrs in page.tags:
                self.assertFalse(any(name.startswith('on') for name in attrs), path.name)
                self.assertNotIn('style', attrs, f'{path.name}: CSP blocks inline styles')
                self.assertNotEqual(tag, 'style', f'{path.name}: CSP blocks inline styles')
                if tag == 'script' and attrs.get('type') != 'application/ld+json':
                    self.assertIn('src', attrs, f'{path.name}: CSP blocks inline scripts')
                if attrs.get('target') == '_blank':
                    self.assertIn('noopener', attrs.get('rel', '').split())
                if tag == 'img':
                    self.assertIn('alt', attrs, path.name)
                if tag == 'meta' and attrs.get('name') == 'viewport':
                    self.assertNotIn('user-scalable=no', attrs['content'])
            policies = [a['content'] for t, a in page.tags if t == 'meta' and a.get('http-equiv') == 'Content-Security-Policy']
            self.assertEqual(len(policies), 1)
            self.assertNotIn("'unsafe-inline'", policies[0])
            directives = {}
            for value in policies[0].split(';'):
                parts = value.split()
                if parts:
                    directives[parts[0]] = parts[1:]
            self.assertNotIn('frame-ancestors', directives,
                             f'{path.name}: frame-ancestors requires an HTTP response header')
            local_scripts = [attrs['src'] for tag, attrs in page.tags
                             if tag == 'script' and attrs.get('src')
                             and not urlsplit(attrs['src']).scheme
                             and not urlsplit(attrs['src']).netloc]
            if local_scripts:
                script_sources = directives.get(
                    'script-src-elem', directives.get('script-src', directives.get('default-src', [])))
                self.assertIn("'self'", script_sources,
                              f'{path.name}: CSP blocks its local scripts')
        photo = Page(ROOT / 'photography.html')
        modal_tag, modal = next((tag, attrs) for tag, attrs in photo.tags
                                if attrs.get('id') == 'photoModal')
        self.assertEqual(modal_tag, 'dialog')
        self.assertTrue(modal.get('aria-label', '').strip() or modal.get('aria-labelledby', '').strip(),
                        'The photo viewer needs an accessible name')
        self.assertTrue(any(t == 'button' and a.get('id') == 'modalCloseBtn' for t, a in photo.tags))

    def test_drafts_and_placeholders_are_not_published(self):
        for path in [*ROOT.rglob('*.html'), *ROOT.rglob('*.xml')]:
            self.assertNotIn('[Placeholder]', path.read_text(encoding='utf-8'), path.name)
        bookmarks = ROOT / 'bookmarks.html'
        if bookmarks.exists():
            self.assertNotIn('(draft)', bookmarks.read_text(encoding='utf-8'))

    def test_search_and_sharing_tags(self):
        titles = []
        for path in ROOT.rglob('*.html'):
            page = Page(path)
            metas = {a.get('name') or a.get('property'): a.get('content', '') for t, a in page.tags if t == 'meta'}
            title = re.search(r'<title>(.*?)</title>', path.read_text(encoding='utf-8')).group(1)
            titles.append(title)
            self.assertIn('Charles Zhao', title, path.name)
            self.assertTrue(metas.get('description'), path.name)
            image = resolve(path, urlsplit(metas['og:image']).path)
            self.assertTrue(image.is_file(), f'{path.name}: missing {image.name}')
            self.assertEqual(sum(t == 'h1' for t, _ in page.tags), 1, path.name)
            if metas.get('robots') != 'noindex':
                self.assertTrue(any(t == 'link' and a.get('rel') == 'canonical' for t, a in page.tags), path.name)
            for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', path.read_text(encoding='utf-8'), re.S):
                json.loads(block)
        self.assertEqual(len(titles), len(set(titles)), 'Page titles must be unique')

    def test_sitemap_lists_only_built_pages(self):
        for url in ElementTree.parse(ROOT / 'sitemap.xml').iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc'):
            target = resolve(ROOT / 'index.html', urlsplit(url.text).path)
            self.assertTrue(target.is_file(), f'sitemap lists missing {url.text}')

    def test_bike_purity_test(self):
        tags = Page(ROOT / 'archives' / 'bike-purity-test.html').tags
        self.assertEqual(sum(t == 'input' and a.get('type') == 'checkbox' for t, a in tags), 100)
        minimums = [int(a['data-min']) for _, a in tags if 'data-min' in a]
        self.assertEqual(minimums, sorted(minimums, reverse=True), 'Score titles must run from highest to lowest')
        self.assertEqual(minimums[-1], 0, 'Every score down to 0 needs a title')
        self.assertTrue(any(t == 'script' and a.get('src') == '/js/bike-purity.js' for t, a in tags))
        preview = 'https://zcharles.com/assets/img/link-preview-bike-purity.png'
        self.assertIn(('meta', {'property': 'og:image', 'content': preview}), tags)
        self.assertTrue((ROOT / 'assets' / 'img' / 'link-preview-bike-purity.png').is_file())

    def test_private_documents_stay_removed(self):
        self.assertEqual([p.name for p in ROOT.rglob('*.pdf')], ['zcharles-resume.pdf'])


if __name__ == '__main__':
    unittest.main()
