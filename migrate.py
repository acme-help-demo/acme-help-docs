#!/usr/bin/env python3
"""Docusaurus -> Mintlify: python3 migrate.py inventory | convert | nav   (run inside the new project)"""
import json, os, re, shutil, sys
SRC = os.environ.get('SRC', '../acme-old')
DOCS = f'{SRC}/docs'

def front(text):
    m = re.match(r'---\n(.*?)\n---\n(.*)', text, re.S)
    fm = dict(l.split(': ', 1) for l in m.group(1).splitlines())
    return fm, m.group(2).strip() + '\n'

def pages():
    for root, _, files in sorted(os.walk(DOCS)):
        for f in sorted(files):
            if f.endswith('.md'):
                p = os.path.join(root, f); rel = os.path.relpath(p, DOCS)[:-3]
                fm, body = front(open(p).read())
                yield rel, fm, body

def inventory():
    rows = []
    for rel, fm, body in pages():
        rows.append({'source_url': f'/docs/{rel}', 'source_title': fm['title'], 'nav_section': os.path.dirname(rel) or 'Docs',
                     'converted_file': f'{rel}.mdx', 'status': 'todo', 'notes': ''})
    json.dump(rows, open('migration-manifest.json', 'w'), indent=2); print(f'{len(rows)} pages listed')

def convert_body(rel, body):
    for kind, tag in [('tip', 'Tip'), ('note', 'Note'), ('warning', 'Warning'), ('danger', 'Danger'), ('info', 'Info')]:
        body = re.sub(rf':::{kind}\n+(.*?)\n+:::', rf'<{tag}>\n\1\n</{tag}>', body, flags=re.S)
    body = re.sub(r'<details>\s*<summary>(.*?)</summary>\s*(.*?)\s*</details>', r'<Accordion title="\1">\n\2\n</Accordion>', body, flags=re.S)
    def image(m):                                   # /img/a.svg -> images/a.svg, copied from static/
        os.makedirs('images', exist_ok=True); shutil.copy(f'{SRC}/static{m.group(2)}', 'images/')
        return f'{m.group(1)}(/images/{os.path.basename(m.group(2))})'
    body = re.sub(r'(!\[[^\]]*\])\((/img/[^)]+)\)', image, body)
    def link(m):                                    # ./shipping.md -> /shipping
        target = os.path.normpath(os.path.join(os.path.dirname(rel), m.group(2)))
        return f'{m.group(1)}(/{target[:-3]})'
    return re.sub(r'(\[[^\]]*\])\(([^)]+\.md)\)', link, body)

def convert():
    manifest = json.load(open('migration-manifest.json'))
    for rel, fm, body in pages():
        h1 = re.match(r'# (.+)\n+', body)
        title = h1.group(1) if h1 else fm['title']
        if h1: body = body[h1.end():]               # Mintlify renders the title itself
        head = f'---\ntitle: "{title}"\n' + (f'sidebarTitle: "{fm["title"]}"\n' if fm['title'] != title else '') + '---\n\n'
        out = f'{rel}.mdx'; os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
        open(out, 'w').write(head + convert_body(rel, body)); print('converted', rel, '->', out)
        for row in manifest:
            if row['converted_file'] == out: row['status'] = 'done'
    json.dump(manifest, open('migration-manifest.json', 'w'), indent=2)

def nav():
    cfg = open(f'{SRC}/docusaurus.config.js').read(); css = open(f'{SRC}/src/css/custom.css').read()
    top = sorted([(int(fm['sidebar_position']), rel) for rel, fm, _ in pages() if '/' not in rel])
    cats = {}
    for d in sorted(os.listdir(DOCS)):
        if os.path.isdir(f'{DOCS}/{d}'):
            c = json.load(open(f'{DOCS}/{d}/_category_.json'))
            items = sorted((int(fm['sidebar_position']), rel) for rel, fm, _ in pages() if rel.startswith(d + '/'))
            cats[c['position']] = {'group': c['label'], 'pages': [r for _, r in items]}
    order = [(p, r) for p, r in top] + [(p, g) for p, g in cats.items()]
    for logo in ('logo.svg', 'favicon.ico'): shutil.copy(f'{SRC}/static/img/{logo}', 'images/')
    docs = {'$schema': 'https://mintlify.com/docs.json', 'theme': 'mint',
            'name': re.search(r"title: '([^']+)'", cfg).group(1), 'description': re.search(r"tagline: '([^']+)'", cfg).group(1),
            'colors': {'primary': re.search(r'--ifm-color-primary: (#\w+)', css).group(1)},
            'logo': {'light': '/images/logo.svg', 'dark': '/images/logo.svg'}, 'favicon': '/images/favicon.ico',
            'navigation': {'groups': [{'group': 'Docs', 'pages': [x for _, x in sorted(order, key=lambda o: o[0])]}]},
            'redirects': {'$ref': './redirects.json'}}
    json.dump(docs, open('docs.json', 'w'), indent=2)
    json.dump([{'source': '/docs/:slug*', 'destination': '/:slug*'}], open('redirects.json', 'w'), indent=2)
    print('wrote docs.json and redirects.json')

if __name__ == '__main__':
    {'inventory': inventory, 'convert': convert, 'nav': nav}[sys.argv[1]]()
