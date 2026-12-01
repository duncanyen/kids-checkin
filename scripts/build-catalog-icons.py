"""Build small transparent UI derivatives from original artwork; originals are untouched."""
import json
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sources = json.loads((ROOT / 'scripts/catalog-icon-sources.json').read_text())
out = ROOT / 'assets/farm/catalog/v1'
out.mkdir(parents=True, exist_ok=True)
for key, spec in sources.items():
    image = Image.open(ROOT / 'assets/farm' / spec['image']).convert('RGBA')
    if spec['type'] == 'atlas':
        metadata = json.loads((ROOT / 'assets/farm' / spec['json']).read_text())['frames']['0']
        f = metadata['frame']
        part = image.crop((f['x'], f['y'], f['x']+f['w'], f['y']+f['h']))
        assert not metadata.get('rotated'), key
        size, pos = metadata['sourceSize'], metadata['spriteSourceSize']
        image = Image.new('RGBA', (size['w'], size['h']))
        image.paste(part, (pos['x'], pos['y']))
    elif spec.get('crop'):
        x, y, w, h = spec['crop']
        image = image.crop((x, y, x+w, y+h))
    image.thumbnail((192, 192), Image.Resampling.LANCZOS)
    image.save(out / (key+'.webp'), format='WEBP', lossless=True, method=6)
print(f'{len(sources)} icons; {sum(p.stat().st_size for p in out.glob("*.webp")):,} bytes')
