import html5lib, json, re, glob, sys, html as H
from xml.etree import ElementTree as ET
ok=True
for f in sorted(glob.glob('out/**/*.html', recursive=True)):
    src=open(f).read()
    p=html5lib.HTMLParser(strict=False, namespaceHTMLElements=False)
    doc=p.parse(src) if 'previews' in f else p.parseFragment(src)
    errs=[e for e in p.errors if e[1] not in ('expected-doctype-but-got-start-tag','expected-doctype-but-got-chars')]
    # JSON-LD
    for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', src, re.S):
        d=json.loads(m); assert d['@context']=='https://schema.org'
    print(('OK  ' if not errs else 'ERR ')+f, errs[:3]); ok&=not errs
# FAQ schema text == visible text
for folder in sorted(glob.glob('out/0[1-5]*')):
    body=[g for g in glob.glob(folder+'/*.html') if 'head_schema' not in g][0]
    vis=re.findall(r'<summary>(.*?)</summary>\s*<p>(.*?)</p>', open(body).read(), re.S)
    vis=[(H.unescape(q),H.unescape(a)) for q,a in vis]
    sch=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', open(folder+'/head_schema.html').read(), re.S).group(1))
    faq=[g for g in sch['@graph'] if g['@type']=='FAQPage'][0]
    s=[(q['name'],q['acceptedAnswer']['text']) for q in faq['mainEntity']]
    match = s==vis
    types=[g['@type'] for g in sch['@graph']]
    print('FAQ match' if match else 'FAQ MISMATCH', folder, len(vis), types); ok&=match
print('ALL OK' if ok else 'FAIL')
