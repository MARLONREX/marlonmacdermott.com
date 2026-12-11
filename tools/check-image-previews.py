from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote
import json

root = Path(__file__).resolve().parents[1]
class Images(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []
        self.tiles = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'img' and attrs.get('src'):
            self.sources.append(attrs['src'])
        if tag == 'a' and attrs.get('class') == 'reference-tile':
            self.tiles.append(attrs['href'])

for page in root.glob('*.html'):
    if page.name in ('files.html', 'index-before-redesign.html', 'index-one-page-redesign.html'):
        continue
    parser = Images()
    html = page.read_text(encoding='utf-8-sig')
    parser.feed(html)
    for src in parser.sources:
        if src.startswith('web-images/'):
            assert (root / unquote(src)).is_file(), (page.name, src)
    if page.name == 'index.html':
        assert parser.tiles[-1] == 'project.html?project=Construction'
        assert html.index('data-filter="weston"') < html.index('>Me</a>')
        print('Homepage image transfer:', round(sum((root / unquote(src)).stat().st_size for src in parser.sources) / 1048576, 2), 'MB')
manifest = json.loads((root / 'web-images/manifest.json').read_text())
for url, sizes in manifest.items():
    assert (root / unquote(url)).is_file()
    for src, width, height in sizes:
        assert (root / src).is_file() and width > 0 and height > 0
print('Preview links, originals, navigation order and last tile verified.')
