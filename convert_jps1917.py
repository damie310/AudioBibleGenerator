"""Convert the specific 1369-page JPS 1917 PDF to Kokoro Bible JSON."""
import argparse
import json
import re
from pathlib import Path
import fitz

BOOKS = 'Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|1 Samuel|2 Samuel|1 Kings|2 Kings|Isaiah|Jeremiah|Ezekiel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Psalms|Proverbs|Job|Song of Songs|Ruth|Lamentations|Ecclesiastes|Esther|Daniel|Ezra|Nehemiah|1 Chronicles|2 Chronicles'.split('|')
COUNTS = [50,40,27,36,34,24,21,31,24,22,25,66,52,48,14,4,9,1,4,7,3,3,3,2,14,3,150,31,42,8,4,5,12,10,12,10,13,29,36]
HEADERS = {b.upper().replace('1 ', 'FIRST ').replace('2 ', 'SECOND '): b for b in BOOKS}

def convert(source):
    books = {}; book = None; chapter = None
    with fitz.open(source) as pdf:
        for page in pdf:
            spans = [s for block in page.get_text('dict')['blocks'] for line in block.get('lines', []) for s in line['spans']]
            headers = [HEADERS[s['text'].strip()] for s in spans if s['size'] >= 19 and s['text'].strip() in HEADERS]
            if not headers: continue
            name = headers[0]
            if name != book:
                book = name; chapter = None; books[book] = {}
            for low, high, name in [(0, h[0][0], headers[0])] + [(y, h[i+1][0] if i+1<len(h) else 600, n) for i,(y,n) in enumerate(h)] if (h := [(s["origin"][1]-20, HEADERS[s["text"].strip()]) for s in spans if s["size"]>=19 and s["text"].strip() in HEADERS and s["origin"][1]>100]) else [(0,600,name)]:
              if name != book:
                book=name; chapter=None; books[book]={}
              for col in (0, 1):
                  items = [s for s in spans if (s['origin'][0] >= 215) == bool(col)]
                  # Footnotes follow a horizontal separator represented by a long blank span.
                  cutoff = min([s['origin'][1] for s in items if len(s['text']) >= 35 and not s['text'].strip()] + [548])
                  events = []
                  for s in items:
                      t = s['text']; x,y = s['origin']; z = s['size']
                      if not t.strip() or y >= cutoff or y < 30 or not low <= y < high: continue
                      if z > 25 and t.strip().isdigit():
                          events.append((y-20,x,'chapter',t.strip())); continue
                      if z >= 15 or not re.search(r'[A-Za-z0-9]',t):
                          # Keep standalone punctuation in body font.
                          if not (10 <= z <= 12 and t.strip() and not any('\u0590' <= c <= '\u05ff' for c in t)): continue
                      if t.strip().isdigit() or (z < 9 and len(t.strip()) == 1): continue
                      if z < 9 and t.strip() != 'ORD': continue
                      if not (10 <= z <= 12 or t.strip() == 'ORD'): continue
                      events.append((y,x,'text',t))
                  # Snap small-cap LORD spans to their parent baseline; sort column top to bottom.
                  events.sort(key=lambda e:(round(e[0],0),e[1]))
                  for y,x,kind,t in events:
                      if kind == 'chapter':
                          chapter = t
                          if chapter in books[book]: raise ValueError(f'Duplicate {book} {chapter}')
                          books[book][chapter] = []
                      elif chapter is not None:
                          books[book][chapter].append(t)
    for b,n in zip(BOOKS,COUNTS):
        if set(books.get(b,{})) != {str(i) for i in range(1,n+1)}: raise ValueError(f'Unexpected chapter count in {b}: {len(books.get(b,{}))}, expected {n}')
    return {'Old Testament': {b:{c:re.sub(r'\s+',' ', ''.join(parts)).strip() for c,parts in books[b].items()} for b in BOOKS}}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('pdf',nargs='?',default='JPS_1917.pdf'); p.add_argument('-o','--output',default='jps1917.json'); p.add_argument('--overwrite',action='store_true'); a=p.parse_args()
    out=Path(a.output)
    if out.exists() and not a.overwrite: p.error('Output exists; use --overwrite to replace it.')
    data=convert(a.pdf)
    out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Saved {out}: 39 books, 929 chapters. Review text before narration.')
if __name__=='__main__': main()
