"""Best-effort Bible PDF/EPUB to Kokoro JSON converter."""
import argparse, json, re, zipfile, posixpath
from pathlib import Path
from xml.etree import ElementTree as ET

OT='Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|1 Samuel|2 Samuel|1 Kings|2 Kings|1 Chronicles|2 Chronicles|Ezra|Nehemiah|Esther|Job|Psalms|Proverbs|Ecclesiastes|Song of Solomon|Isaiah|Jeremiah|Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi'.split('|')
NT='Matthew|Mark|Luke|John|Acts|Romans|1 Corinthians|2 Corinthians|Galatians|Ephesians|Philippians|Colossians|1 Thessalonians|2 Thessalonians|1 Timothy|2 Timothy|Titus|Philemon|Hebrews|James|1 Peter|2 Peter|1 John|2 John|3 John|Jude|Revelation'.split('|')
AP='1 Esdras|2 Esdras|Tobit|Judith|Additions to Esther|Esther (Greek)|Wisdom of Solomon|Sirach|Baruch|Letter of Jeremiah|Prayer of Azariah|Song of the Three Holy Children|Susanna|Bel and the Dragon|Prayer of Manasseh|1 Maccabees|2 Maccabees|3 Maccabees|4 Maccabees|Psalm 151|Odes'.split('|')
NAMES={b.casefold():b for b in OT+NT+AP}
NAMES.update({'psalm':'Psalms','song of songs':'Song of Solomon','ecclesiasticus':'Sirach','wisdom':'Wisdom of Solomon','greek esther':'Esther (Greek)','acts of the apostles':'Acts','revelation of john':'Revelation'})
BOOK=re.compile(r'^('+ '|'.join(re.escape(x) for x in sorted(NAMES,key=len,reverse=True))+r')(?:\s+(?:chapter\s+)?(\d+))?\s*$',re.I)
CHAPTER=re.compile(r'^chapter\s+(\d+)\s*[:.]?$',re.I)

def lines_from(path):
    if path.suffix.lower()=='.pdf':
        import pymupdf
        with pymupdf.open(path) as doc:
            for page in doc:
                yield from page.get_text(sort=True).splitlines()
    elif path.suffix.lower()=='.epub':
        from bs4 import BeautifulSoup
        with zipfile.ZipFile(path) as z:
            root=ET.fromstring(z.read('META-INF/container.xml'))
            opf=root.find('.//{*}rootfile').attrib['full-path']; pkg=ET.fromstring(z.read(opf))
            manifest={x.attrib['id']:x.attrib['href'] for x in pkg.findall('.//{*}manifest/{*}item')}
            from urllib.parse import unquote
            for item in pkg.findall('.//{*}spine/{*}itemref'):
                href=manifest[item.attrib['idref']]; name=posixpath.normpath(posixpath.join(posixpath.dirname(opf),unquote(href)))
                soup=BeautifulSoup(z.read(name),'html.parser')
                for tag in soup.select('script,style,nav,aside,[epub\\:type="footnote"]'): tag.decompose()
                for tag in soup.find_all(['h1','h2','h3','h4','h5','h6','p','li']):
                    if tag.find_parent(['p','li']): continue
                    yield ' '.join(tag.get_text(' ',strip=True).split())
    else: raise ValueError('Choose a PDF or EPUB file.')

def parse(lines, bare=False):
    data={s:{} for s in ('Old Testament','Apocrypha','New Testament')}; warnings=[]; book=None; chapter=None; buf=[]
    def flush():
        if book is None or chapter is None or not buf: return
        section='Old Testament' if book in OT else 'New Testament' if book in NT else 'Apocrypha'
        chapters=data[section].setdefault(book,{})
        if str(chapter) in chapters: raise ValueError(f'Duplicate chapter {book} {chapter}; check headings or table of contents.')
        chapters[str(chapter)]=' '.join(buf); buf.clear()
    for raw in lines:
        line=' '.join(raw.split())
        if not line: continue
        m=BOOK.fullmatch(line)
        if m:
            flush(); book=NAMES[m[1].casefold()]; chapter=int(m[2]) if m[2] else None; buf.clear(); continue
        m=CHAPTER.fullmatch(line) or (re.fullmatch(r'(\d+)',line) if bare else None)
        if m and book:
            flush(); chapter=int(m[1]); buf.clear(); continue
        if book and chapter is not None: buf.append(line)
    flush()
    if not any(data.values()): raise ValueError('No chapters recognized. Try a text-based edition with explicit book and chapter headings.')
    for books in data.values():
        for b,chs in books.items():
            nums=sorted(map(int,chs)); missing=set(range(1,max(nums)+1))-set(nums)
            if missing: warnings.append(f'{b}: missing chapters {sorted(missing)}')
    return data,warnings

def convert(path, bare=False, sbl=False):
    if sbl:
        from sbl_extract import extract
        return extract(path),[]
    return parse(lines_from(path),bare)

def report(data,warnings):
    return '\n'.join([f'{s}: {len(b)} books, {sum(map(len,b.values()))} chapters' for s,b in data.items()]+warnings+['Review the extracted text and completeness before generating audio.'])

def save(data,path,overwrite=False):
    with Path(path).open('w' if overwrite else 'x',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=2)

def gui():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk(); root.title('Bible PDF / EPUB Converter'); root.geometry('720x500'); root.minsize(480,300)
    source=tk.StringVar(); output=tk.StringVar(); bare=tk.BooleanVar(); sbl=tk.BooleanVar()
    def browse():
        p=filedialog.askopenfilename(filetypes=[('Bible files','*.pdf *.epub')]);
        if p: source.set(p); output.set(str(Path(p).with_suffix('.json')))
    def destination():
        p=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON','*.json')]);
        if p: output.set(p)
    for label,var,fn in [('Source',source,browse),('Output',output,destination)]:
        row=ttk.Frame(root); row.pack(fill='x',padx=10,pady=5); ttk.Label(row,text=label,width=10).pack(side='left'); ttk.Entry(row,textvariable=var).pack(side='left',fill='x',expand=True); ttk.Button(row,text='Browse',command=fn).pack(side='left')
    ttk.Checkbutton(root,text='Recognize standalone chapter numbers (may confuse page numbers)',variable=bare).pack(anchor='w',padx=10)
    ttk.Checkbutton(root,text='SBL Study Bible EPUB layout',variable=sbl).pack(anchor='w',padx=10)
    actions=ttk.Frame(root); actions.pack(fill='x',padx=10,pady=8)
    preview=ttk.Frame(root); preview.pack(fill='both',expand=True,padx=10,pady=5)
    log=tk.Text(preview,wrap='word',height=8); scrollbar=ttk.Scrollbar(preview,command=log.yview); log.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side='right',fill='y'); log.pack(side='left',fill='both',expand=True)
    def run():
        try:
            if not source.get().strip() or not output.get().strip(): raise ValueError('Select a source file and output JSON path first.')
            data,w=convert(Path(source.get()),bare.get(),sbl.get()); log.delete('1.0','end'); log.insert('end',report(data,w)+'\n\n')
            for section,books in data.items():
                for b,chs in books.items(): log.insert('end',f'{b}: {len(chs)} chapters\n{next(iter(chs.values()))[:180]}\n\n')
            if messagebox.askyesno('Save JSON','Review the preview. Save extracted chapters?'):
                p=Path(output.get()); overwrite=p.exists() and messagebox.askyesno('Overwrite?',str(p));
                if not p.exists() or overwrite:
                    save(data,p,overwrite); messagebox.showinfo('Conversion complete',f'Saved JSON to {p}')
        except Exception as e: messagebox.showerror('Conversion failed',str(e))
    ttk.Button(actions,text='Convert and preview',command=run).pack(side='left'); root.mainloop()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source',nargs='?',type=Path); p.add_argument('-o','--output',type=Path); p.add_argument('--bare-chapters',action='store_true'); p.add_argument('--sbl',action='store_true'); p.add_argument('--preview',action='store_true'); p.add_argument('--overwrite',action='store_true'); a=p.parse_args()
    if a.source is None: return gui()
    data,w=convert(a.source,a.bare_chapters,a.sbl); print(report(data,w))
    if not a.preview: save(data,a.output or a.source.with_suffix('.json'),a.overwrite)
if __name__=='__main__': main()
