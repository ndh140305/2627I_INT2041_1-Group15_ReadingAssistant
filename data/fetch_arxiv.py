import urllib.request, urllib.parse, json, os, time, re, statistics
import xml.etree.ElementTree as ET
import pymupdf

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")
os.makedirs(BASE, exist_ok=True)
NS = {'a': 'http://www.w3.org/2005/Atom', 'arxiv': 'http://arxiv.org/schemas/atom'}

QUERIES = ['cat:cs.CL', 'cat:cs.LG', 'cat:eess.SP', 'cat:physics.comp-ph',
           'cat:math.NA', 'cat:q-bio.QM', 'cat:eess.AS', 'cat:cs.CV']

seen, cands = set(), []
for q in QUERIES:
    url = 'https://export.arxiv.org/api/query?' + urllib.parse.urlencode({
        'search_query': q, 'start': 0, 'max_results': 6,
        'sortBy': 'submittedDate', 'sortOrder': 'descending'})
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'cmdc-source-picker/1.0'})
        data = urllib.request.urlopen(req, timeout=30).read()
    except Exception as e:
        print('QUERY FAIL', q, e)
        continue
    root = ET.fromstring(data)
    for e in root.findall('a:entry', NS):
        eid = e.find('a:id', NS).text
        m = re.search(r'abs/([^ ]+)', eid)
        aid = m.group(1) if m else eid
        base_id = re.sub(r'v\d+$', '', aid)
        if base_id in seen:
            continue
        seen.add(base_id)
        pdf = None
        for l in e.findall('a:link', NS):
            if l.get('title') == 'pdf' or l.get('type') == 'application/pdf':
                pdf = l.get('href')
        title = ' '.join(e.find('a:title', NS).text.split())
        lic = e.find('arxiv:license', NS)
        lic = lic.text if lic is not None else ''
        if pdf:
            cands.append({'id': base_id, 'title': title,
                          'pdf': pdf.replace('http://', 'https://'),
                          'license': lic, 'cat': q})
    time.sleep(1)

print('candidates (metadata):', len(cands))


def analyze(path):
    d = pymupdf.open(path)
    n = d.page_count
    chars, widths = 0, []
    for i in range(min(n, 8)):
        p = d[i]
        chars += len(p.get_text())
        W = p.rect.width
        for b in p.get_text('blocks'):
            x0, y0, x1, y1, txt = b[0], b[1], b[2], b[3], b[4]
            if len(txt.strip()) > 40:
                widths.append((x1 - x0) / W)
    d.close()
    med = statistics.median(widths) if widths else 0
    return n, chars, med


results = []
CAP = 18
downloaded = 0
for i, c in enumerate(cands):
    if downloaded >= CAP:
        break
    fn = os.path.join(BASE, f"cand_{i:02d}_{c['id'].replace('/', '_')}.pdf")
    try:
        if not os.path.exists(fn):
            req = urllib.request.Request(c['pdf'], headers={'User-Agent': 'cmdc-source-picker/1.0'})
            blob = urllib.request.urlopen(req, timeout=90).read()
            open(fn, 'wb').write(blob)
            downloaded += 1
            time.sleep(0.5)
        n, chars, med = analyze(fn)
        ok = (6 <= n <= 30) and chars > 8000 and med >= 0.55
        c.update({'file': fn, 'pages': n, 'chars': chars,
                  'medwidth': round(med, 3), 'ok': ok})
        print(f"{i:02d} pages={n:3d} chars={chars:7d} medw={med:.2f} "
              f"ok={int(ok)} {c['id']} {c['title'][:55]}")
    except Exception as e:
        c.update({'file': fn, 'error': str(e), 'ok': False})
        print(f"{i:02d} ERROR {c['id']} {e}")

json.dump(results, open(os.path.join(os.path.dirname(BASE), 'candidates.json'),
                        'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('done; candidates.json written')
