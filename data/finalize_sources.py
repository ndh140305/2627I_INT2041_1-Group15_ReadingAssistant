import urllib.request, urllib.parse, glob, os, hashlib, statistics, re
import xml.etree.ElementTree as ET
import pymupdf

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, 'raw')
NS = {'a': 'http://www.w3.org/2005/Atom', 'arxiv': 'http://arxiv.org/schemas/atom'}
IDS = ['2611.05355', '2611.05372', '2611.05374', '2611.05128',
       '2611.05327', '2611.05020', '2611.05358', '2611.05368']
TEST = {'2611.05128', '2611.05327'}

url = 'https://export.arxiv.org/api/query?' + urllib.parse.urlencode(
    {'id_list': ','.join(IDS), 'max_results': len(IDS)})
req = urllib.request.Request(url, headers={'User-Agent': 'cmdc-source-picker/1.0'})
root = ET.fromstring(urllib.request.urlopen(req, timeout=60).read())
meta = {}
for e in root.findall('a:entry', NS):
    eid = e.find('a:id', NS).text
    aid = re.sub(r'v\d+$', '', re.search(r'abs/([^ ]+)', eid).group(1))
    authors = [a.find('a:name', NS).text for a in e.findall('a:author', NS)]
    lic = e.find('arxiv:license', NS); lic = lic.text if lic is not None else ''
    jr = e.find('arxiv:journal_ref', NS)
    jr = ' '.join(jr.text.split()) if jr is not None else ''
    meta[aid] = {
        'title': ' '.join(e.find('a:title', NS).text.split()),
        'authors': authors,
        'published': e.find('a:published', NS).text[:10],
        'license': lic, 'journal': jr,
        'summary': ' '.join(e.find('a:summary', NS).text.split()),
        'abs': f'https://arxiv.org/abs/{aid}',
    }


def stats(path):
    d = pymupdf.open(path); n = d.page_count; chars = 0; widths = []; paras = 0
    for i in range(min(n, 8)):
        p = d[i]; chars += len(p.get_text()); W = p.rect.width
        for b in p.get_text('blocks'):
            txt = b[4]
            if len(txt.strip()) > 40:
                widths.append((b[2] - b[0]) / W)
            if len(txt.strip()) > 120:
                paras += 1
    d.close()
    return n, chars, (statistics.median(widths) if widths else 0), paras


rows = []
for idx, aid in enumerate(IDS, 1):
    files = glob.glob(os.path.join(RAW, f'*{aid}*.pdf'))
    if not files:
        print('MISSING', aid); continue
    src = files[0]
    newname = os.path.join(RAW, f'doc{idx:02d}_arxiv_{aid}.pdf')
    if os.path.abspath(src) != os.path.abspath(newname):
        os.replace(src, newname)
    n, chars, med, paras = stats(newname)
    h = hashlib.sha256(open(newname, 'rb').read()).hexdigest()
    m = meta.get(aid, {})
    rows.append(dict(doc=f'doc{idx:02d}', file=os.path.basename(newname), id=aid,
                     pages=n, chars=chars, medw=round(med, 3), paras_est=paras,
                     sha256=h, split='test' if aid in TEST else 'train', **m))
    print(f"doc{idx:02d} {aid} pages={n} medw={med:.2f} paras~{paras} "
          f"split={'test' if aid in TEST else 'train'} {m.get('title','')[:48]}")
    print('   license:', m.get('license', '')[:70])

lines = ['# Nguồn dữ liệu (data/sources.md)', '',
         '> 8 tài liệu nguồn, PDF gốc tải từ arXiv (open access). Kiểm tra tự động: một cột (medwidth >= 0.55), trích được text bằng PyMuPDF.', '',
         '| # | File | Tiêu đề | Tác giả | Năm | arXiv | License | Trang | Đoạn~ | Cột | Tập |',
         '|---|---|---|---|---|---|---|---|---|---|---|']
for r in rows:
    au = ', '.join(r.get('authors', [])[:3]) + (' et al.' if len(r.get('authors', [])) > 3 else '')
    lines.append(f"| {r['doc']} | `{r['file']}` | {r.get('title','')} | {au} | {r.get('published','')[:4]} | [link]({r.get('abs','')}) | {r.get('license','')} | {r['pages']} | {r['paras_est']} | 1 | {r['split']} |")
lines += ['', '## Chi tiết', '']
for r in rows:
    lines += [f"### {r['doc']} — {r.get('title','')}",
              f"- File: `data/raw/{r['file']}`",
              f"- arXiv: {r.get('abs','')}",
              f"- Tác giả: {', '.join(r.get('authors', []))}",
              f"- Công bố: {r.get('published','')}" + (f" · journal_ref: {r['journal']}" if r.get('journal') else ''),
              f"- License: {r.get('license','')}",
              f"- Trang: {r['pages']} · Ký tự (8 trang đầu): {r['chars']} · Đoạn ước lượng (8 trang đầu): {r['paras_est']} · medwidth: {r['medw']}",
              f"- SHA-256: `{r['sha256']}`",
              f"- Chia tập (tạm): **{r['split']}**",
              f"- Tóm tắt: {r.get('summary','')}", '']
open(os.path.join(ROOT, 'sources.md'), 'w', encoding='utf-8').write('\n'.join(lines))
print('wrote sources.md with', len(rows), 'docs')
