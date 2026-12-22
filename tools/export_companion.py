"""Package the standalone companion demo with no API, network fetches, or user data."""
from base64 import b64encode
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'public' / 'companion'


def read(name):
    return (ART / name).read_text('utf-8')


def data_url(name, mime):
    return 'data:' + mime + ';base64,' + b64encode((ART / name).read_bytes()).decode('ascii')


def main():
    page = read('index.html').replace('<link rel="stylesheet" href="preview.css">',
                                      '<style>' + read('preview.css') + '</style>')
    page = re.sub(r'<script defer src="[^"]+"></script>', '', page)
    room = read('room.js')
    substitutions = {
        'dir+\'scene.min.js\'': repr(data_url('scene.min.js', 'text/javascript')),
        'this.assetRoot+\'lin.png\'': repr(data_url('lin.png', 'image/png')),
        'this.assetRoot+\'classroom.png\'': repr(data_url('classroom.png', 'image/png')),
        '<link rel="stylesheet" href="${this.assetRoot}room.css">':
            '<style>' + read('room.css') + '</style>'
    }
    for before, after in substitutions.items():
        if room.count(before) != 1:
            raise RuntimeError('Check demo asset reference: ' + before)
        room = room.replace(before, after)
    sources = [read('dialogue.js'), read('portrait.js'), room]
    scripts = ''.join('<script>' + s + '</script>' for s in sources)
    license_text = '<!--\n' + read('THREE-LICENSE.txt') + '\n-->'
    out = ROOT / 'private' / '音乐教室-对话陪练.html'
    out.parent.mkdir(exist_ok=True)
    out.write_text(page.replace('</body>', scripts + license_text + '</body>'), 'utf-8')
    print(out)


if __name__ == '__main__':
    main()
