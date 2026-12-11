"""Generate web previews without changing original artwork; rerun after adding images."""
from pathlib import Path
from urllib.parse import unquote, quote
from PIL import Image, ImageOps
import hashlib, json, re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'web-images'
OUT.mkdir(exist_ok=True)
manifest = {}
previous = json.loads((OUT / 'manifest.json').read_text()) if (OUT / 'manifest.json').exists() else {}
original_urls = {size[0]: url for url, sizes in previous.items() for size in sizes}
original_bytes = preview_bytes = 0

def variants(url):
    global original_bytes, preview_bytes
    url = original_urls.get(url, url)
    if url in manifest:
        return manifest[url]
    path = ROOT / unquote(url)
    if not path.is_file() or path.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'):
        return None
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA' if 'A' in source.getbands() else 'RGB')
        sizes = []
        for width in (640, 1920):
            target = OUT / f'{key}-{width}.webp'
            copy = image.copy()
            copy.thumbnail((width, 100000), Image.Resampling.LANCZOS)
            if not target.exists() or target.stat().st_mtime < path.stat().st_mtime:
                copy.save(target, 'WEBP', quality=85, method=6)
            sizes.append((target.relative_to(ROOT).as_posix(), copy.width, copy.height))
        original_bytes += path.stat().st_size
        preview_bytes += (ROOT / sizes[1][0]).stat().st_size
    manifest[url] = sizes
    return sizes

for page in ROOT.glob('*.html'):
    if page.name in ('files.html', 'index-before-redesign.html', 'index-one-page-redesign.html'):
        continue
    html = page.read_text(encoding='utf-8-sig')
    home = page.name in ('index.html', 'work.html')
    count = [0]
    def optimise(match):
        tag = match.group()
        src = re.search(r'\bsrc="([^"]+)"', tag)
        if not src:
            return tag
        sizes = variants(src[1])
        if not sizes:
            return tag
        count[0] += 1
        selected = sizes[0 if home else 1]
        tag = tag.replace(src[0], f'src="{selected[0]}"')
        tag = re.sub(r'\s+(?:loading|decoding|width|height|fetchpriority|srcset|sizes)="[^"]*"', '', tag)
        eager = count[0] <= (4 if home else 1)
        attrs = f' width="{selected[1]}" height="{selected[2]}" decoding="async" loading="{"eager" if eager else "lazy"}"'
        if eager and count[0] == 1:
            attrs += ' fetchpriority="high"'
        return tag[:-1] + attrs + '>'
    html = re.sub(r'<img\b[^>]*>', optimise, html)
    # Keep the institution filter immediately above Me.
    button = re.search(r'<button\b[^>]*data-filter="weston"[^>]*>.*?</button>', html, re.S)
    if button and '<a href="about.html">Me</a>' in html:
        html = html.replace(button[0], '')
        html = html.replace('<a href="about.html">Me</a>', button[0] + '\n      <a href="about.html">Me</a>')
    if home:
        tile = re.search(r'<a\b[^>]*class="reference-tile"[^>]*href="project.html\?project=Construction"[^>]*>.*?</a>', html, re.S)
        if tile:
            html = html.replace(tile[0], '')
            end = html.index('</div>', html.index('class="reference-grid"'))
            html = html[:end] + tile[0] + '\n    ' + html[end:]
    page.write_text(html, encoding='utf-8')

for file in (ROOT / 'project-data').glob('*.json'):
    project = json.loads(file.read_text(encoding='utf-8-sig'))
    for image in project.get('images', []):
        sizes = variants(image['url'])
        if sizes:
            image['preview'], image['width'], image['height'] = sizes[1]
    cover = project.get('cover') or (project.get('images') or [{}])[0].get('url')
    if cover and (sizes := variants(cover)):
        project['coverPreview'] = sizes[0][0]
    file.write_text(json.dumps(project, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

(OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(f'{len(manifest)} originals preserved; full-size sources {original_bytes / 1048576:.1f} MB; page previews {preview_bytes / 1048576:.1f} MB')
