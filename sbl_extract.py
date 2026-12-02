import argparse, json, re, zipfile
from pathlib import Path
from bs4 import BeautifulSoup

def extract(source):
    books = {}
    with zipfile.ZipFile(source) as epub:
        for name in epub.namelist():
            if not name.endswith('.xhtml'): continue
            raw = epub.read(name)
            if not re.search(rb'id="ch\d+"', raw): continue
            soup = BeautifulSoup(raw, 'html.parser')
            for chapter in soup.find_all(id=re.compile(r'^ch\d{5}$')):
                heading = chapter.select_one('p.cn')
                if not heading: continue
                code = int(chapter['id'][2:4]); number = int(chapter['id'][4:])
                book = re.sub(r'\s+\d+$', '', ' '.join(heading.get_text().split()))
                if book == 'Psalm': book = 'Psalms'
                if code == 71: book = 'Sirach'
                section = 'Old Testament' if code <= 39 else 'New Testament' if code <= 66 else 'Apocrypha'
                for tag in chapter.select('.fnref, .idx, .cn, .ah2, .ahaft2, .bhaft2, .chaft, .cs, .sec, .psec, .psec1'):
                    if tag.parent is not None: tag.decompose()
                for tag in chapter.find_all(id=re.compile(r'^v\d+')):
                    if tag.name in ('span','a'): tag.replace_with(' ')
                paragraphs = [' '.join(p.get_text().split()) for p in chapter.find_all('p')]
                text = '\n'.join(p for p in paragraphs if p)
                if not text: raise ValueError(f'Empty chapter: {book} {number}')
                chapters = books.setdefault((section,code,book), {})
                if number in chapters: raise ValueError(f'Duplicate: {book} {number}')
                chapters[number] = text
    result = {s:{} for s in ('Old Testament','Apocrypha','New Testament')}
    for (section,code,book), chapters in sorted(books.items(),key=lambda x:x[0][1]):
        if set(chapters) != set(range(0 if code == 71 else 1,max(chapters)+1)): print(f'Warning: chapter gaps in {book}')
        result[section][book] = {str(n): chapters[n] for n in sorted(chapters)}
    return result

def main():
    p=argparse.ArgumentParser(); p.add_argument('epub',type=Path); p.add_argument('-o','--output',type=Path,default=Path('nrsvue.json')); p.add_argument('--overwrite',action='store_true'); p.add_argument('--preview',action='store_true'); a=p.parse_args()
    data=extract(a.epub)
    for section,books in data.items(): print(f'{section}: {len(books)} books, {sum(map(len,books.values()))} chapters')
    if a.preview: return
    with a.output.open('w' if a.overwrite else 'x',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=2)
    print(f'Saved {a.output}')
if __name__=='__main__': main()
