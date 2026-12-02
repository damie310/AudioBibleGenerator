"""Match EPUB headwords against English Wiktionary data extracted by Wiktextract."""
import argparse, json, zipfile, re, gzip
from pathlib import Path
from bs4 import BeautifulSoup

# Webb pronunciation key, interpreted as broad rhotic American English.
KEY = dict(zip('air uhr ah ay aw ch eh ee ew eye ih oh oi oo or ou ye zh sh th ng ck a b d e f g h i j k l m n o p r s t u v w y z c x'.split(),
    'ɛɹ ɝ ɑ eɪ ɔ tʃ ɛ i ju aɪ ɪ oʊ ɔɪ u ɔɹ aʊ aɪ ʒ ʃ θ ŋ k æ b d ɛ f ɡ h ɪ dʒ k l m n ɑ p ɹ s t ʌ v w j z k ks'.split()))
KEY.update({'uh':'ə','ahr':'ɑɹ','eer':'ɪɹ','ur':'ɝ','er':'ɝ','oy':'ɔɪ','ow':'aʊ','igh':'aɪ','ai':'eɪ','au':'ɔ','dh':'ð','qu':'kw'})
TOKENS=sorted(KEY,key=len,reverse=True)

def extract_entries(path):
    entries={}
    with zipfile.ZipFile(path) as z:
        for f in z.namelist():
            if not re.fullmatch(r'text/part00(?:0[6-9]|[12][0-9]|3[01])\.html',f): continue
            for p in BeautifulSoup(z.read(f),'html.parser').find_all('p'):
                t=p.get_text('',strip=False).strip()
                if ':' not in t: continue
                name,respelling=t.split(':',1)
                # c4 is the guide's bold emphasis span.
                bold=[x.get_text(strip=True) for x in p.select('span.c4, b, strong')]
                entries.setdefault(name.strip(),[]).append((respelling.strip(),bold))
    return entries

def extract(path):
    return sorted(extract_entries(path),key=str.casefold)

def convert(respelling,bold):
    variants=re.split(r'\s+or\s+|\s*/\s*',respelling,flags=re.I)
    value=variants[0].strip()
    if not re.fullmatch(r'[A-Za-z\s-]+',value): raise ValueError('Unrecognized notation')
    syllables=re.split(r'[-\s]+',value)
    stressed=[i for i,x in enumerate(syllables) if x.isupper()]
    primary=next((i for i,x in enumerate(syllables) if x in bold and i in stressed),stressed[0] if stressed else None)
    flags=[]
    if len(variants)>1: flags.append('Alternative pronunciation; first selected')
    if len(stressed)>1 and not any(x in bold for x in syllables): flags.append('Primary stress inferred')
    if len(syllables)>1 and primary is None: flags.append('No explicit stress')
    result=[]
    for i,syllable in enumerate(syllables):
        x=syllable.lower(); out=''
        while x:
            token=next((k for k in TOKENS if x.startswith(k)),None)
            if token is None: raise ValueError('Unknown symbol: '+x)
            sound=KEY[token]
            if token=='uh' and i in stressed: sound='ʌ'
            out+=sound; x=x[len(token):]
        if not any(c in out for c in 'æɑɛeiɪɔouʊəʌɝa'): raise ValueError('No vowel in syllable')
        result.append(('ˈ' if i==primary and len(syllables)>1 else 'ˌ' if i in stressed and len(syllables)>1 else '')+out)
    return ''.join(result),flags

def rank(sound):
    tags=set(sound.get('tags',[]))
    return (0 if tags & {'US','General-American','American'} else 2 if tags & {'UK','Received-Pronunciation','British'} else 1, 0 if sound['ipa'].startswith('/') else 1)

def build(epub, database, output, progress=lambda *a: None):
    from urllib.parse import quote
    entries=extract_entries(epub)
    names=sorted(entries,key=str.casefold)
    if not names: raise ValueError('No headwords found. This extractor expects the Webb guide EPUB.')
    wanted=set(names); matches={}; output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    opener=gzip.open if str(database).endswith('.gz') else open
    total=Path(database).stat().st_size
    with open(database,'rb') as raw:
        import io
        stream=gzip.GzipFile(fileobj=raw) if str(database).endswith('.gz') else raw
        with io.TextIOWrapper(stream,encoding='utf-8') as f:
            for i,line in enumerate(f,1):
                e=json.loads(line); word=e.get('word')
                if word in wanted and e.get('lang_code')=='en':
                    for sound in e.get('sounds',[]):
                        ipa=sound.get('ipa','')
                        if len(ipa)>2 and ((ipa.startswith('/') and ipa.endswith('/')) or (ipa.startswith('[') and ipa.endswith(']'))):
                            matches.setdefault(word,[]).append({'ipa':ipa,'tags':sound.get('tags',[]),'pos':e.get('pos','')})
                if i%10000==0: progress(min(99,100*raw.tell()/max(total,1)),f'Scanned {i:,} entries; {len(matches):,} names matched')
    result={}; review={}
    for word,sounds in sorted(matches.items()):
        sounds.sort(key=lambda s:(0 if s['pos']=='name' else 1,rank(s)))
        result[word]=sounds[0]['ipa'][1:-1]
        review[word]={'source':'https://en.wiktionary.org/wiki/'+quote(word.replace(' ','_')),'candidates':sounds}
    wiki_count=len(result); fallback={}; issues={}
    for word in names:
        if word in result: continue
        for respelling,bold in entries[word]:
            try:
                ipa,flags=convert(respelling,bold)
            except ValueError as exc:
                issues[word]=str(exc); continue
            result[word]=fallback[word]=ipa
            review[word]={'source':'Webb guide; automatic broad IPA conversion','flags':flags}
            if flags: issues[word]='; '.join(flags)
            else: issues.pop(word,None)
            break
    for path,data in [(output.parent/'webb_fallback_ipa.json',fallback),(output.parent/'review_names.json',issues),(output,result),(output.parent/'biblical_names.json',names),(output.parent/'ipa_sources.json',review),(output.parent/'missing_names.json',[n for n in names if n not in result])]:
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    msg=f'{wiki_count:,} Wiktionary; {len(fallback):,} Webb conversions; {len(names)-len(result):,} missing (of {len(names):,}).'
    progress(100,msg); return msg

def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import threading, queue, urllib.request, urllib.parse, os, webbrowser
    root=tk.Tk(); root.title('Biblical IPA Dictionary Builder'); root.geometry('820x440'); root.minsize(680,400)
    base=Path(__file__).resolve().parent
    epubs=list(base.glob('*.epub')); dbs=list(base.glob('*.jsonl'))+list(base.glob('*.jsonl.gz'))
    epub=tk.StringVar(value=str(epubs[0]) if len(epubs)==1 else '')
    db=tk.StringVar(value=str(dbs[0]) if len(dbs)==1 else '')
    out=tk.StringVar(value=str(base)); url=tk.StringVar(value='https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz')
    status=tk.StringVar(value='Select your EPUB and database, or download the database.'); percent=tk.DoubleVar(); events=queue.Queue(); controls=[]
    frame=ttk.Frame(root,padding=18); frame.pack(fill='both',expand=True); frame.columnconfigure(1,weight=1)
    def field(row,label,var,choose):
        ttk.Label(frame,text=label).grid(row=row,column=0,sticky='w',pady=8)
        entry=ttk.Entry(frame,textvariable=var); entry.grid(row=row,column=1,sticky='ew',padx=8); controls.append(entry)
        b=ttk.Button(frame,text='Browse',command=choose); b.grid(row=row,column=2); controls.append(b)
    def pick(var,types):
        v=filedialog.askopenfilename(filetypes=types); var.set(v) if v else None
    def folder():
        v=filedialog.askdirectory(); out.set(v) if v else None
    field(0,'Pronunciation EPUB',epub,lambda:pick(epub,[('EPUB','*.epub')]))
    field(1,'Wiktionary database',db,lambda:pick(db,[('JSONL database','*.jsonl *.jsonl.gz'),('All files','*')]))
    field(2,'Output folder',out,folder)
    ttk.Label(frame,text='Download URL').grid(row=3,column=0,sticky='w'); entry=ttk.Entry(frame,textvariable=url); entry.grid(row=3,column=1,columnspan=2,sticky='ew',padx=8); controls.append(entry)
    def report(p,msg): events.put(('progress',p,msg))
    def start(job):
        for c in controls:c.configure(state='disabled')
        percent.set(0)
        def worker():
            try: events.put(('done',job()))
            except Exception as e: events.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def download():
        address=url.get().strip(); name=Path(urllib.parse.urlparse(address).path).name
        if not name.endswith(('.jsonl','.jsonl.gz')) or not address.startswith('https://'):
            messagebox.showerror('URL','Enter a direct HTTPS JSONL or JSONL.GZ download URL.'); return
        dest=Path(out.get())/name
        if dest.exists() and not messagebox.askyesno('Replace database?',str(dest)): return
        def job():
            dest.parent.mkdir(parents=True,exist_ok=True); temp=dest.with_name(dest.name+'.part')
            try:
                with urllib.request.urlopen(address,timeout=60) as response, open(temp,'wb') as f:
                    total=int(response.headers.get('Content-Length') or 0); n=0
                    while True:
                        chunk=response.read(1024*1024)
                        if not chunk: break
                        f.write(chunk); n+=len(chunk); report(100*n/total if total else 0,f'Downloaded {n/1048576:,.0f} MiB')
                if total and n!=total: raise IOError('Incomplete download')
                os.replace(temp,dest)
            except Exception:
                temp.unlink(missing_ok=True); raise
            events.put(('database',str(dest))); return 'Database downloaded. Ready to generate.'
        start(job)
    def generate():
        a,b,c=epub.get(),db.get(),out.get()
        if not Path(a).is_file() or not Path(b).is_file() or not c.strip():
            messagebox.showerror('Missing input','Select an existing EPUB, database and output folder.'); return
        if any((Path(c)/n).exists() for n in ['pronunciation_ipa.json','biblical_names.json','ipa_sources.json','missing_names.json','webb_fallback_ipa.json','review_names.json']) and not messagebox.askyesno('Replace output?','Replace existing dictionary output files?'): return
        start(lambda:build(a,b,Path(c)/'pronunciation_ipa.json',report))
    buttons=ttk.Frame(frame); buttons.grid(row=4,column=0,columnspan=3,sticky='ew',pady=15)
    for label,cmd in [('Download database',download),('Generate IPA Dictionary',generate)]:
        b=ttk.Button(buttons,text=label,command=cmd); b.pack(side='left',padx=(0,8)); controls.append(b)
    ttk.Button(buttons,text='Kaikki website',command=lambda:webbrowser.open('https://kaikki.org/dictionary/English/')).pack(side='left')
    ttk.Progressbar(frame,variable=percent,maximum=100).grid(row=5,column=0,columnspan=3,sticky='ew',pady=8)
    ttk.Label(frame,textvariable=status,wraplength=650).grid(row=6,column=0,columnspan=3,sticky='w')
    ttk.Label(frame,text='Database may require several GB of disk space. If the default URL fails, copy the current direct download link from Kaikki. IPA output requires Kokoro compatibility review.',wraplength=650).grid(row=7,column=0,columnspan=3,sticky='w',pady=16)
    def poll():
        try:
            while True:
                event=events.get_nowait(); kind=event[0]
                if kind=='progress':percent.set(event[1]); status.set(event[2])
                elif kind=='database':db.set(event[1])
                else:
                    for c in controls:c.configure(state='normal')
                    status.set(event[1])
                    if kind=='error':messagebox.showerror('Operation failed',event[1])
                    else:percent.set(100); messagebox.showinfo('Complete',event[1])
        except queue.Empty:pass
        root.after(100,poll)
    root.after(100,poll); root.mainloop()

def main():
    import sys
    if len(sys.argv)==1 or sys.argv[1:]==['--gui']: return gui()
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('epub'); p.add_argument('wiktionary',nargs='?'); p.add_argument('--output',default='pronunciation_ipa.json'); a=p.parse_args()
    if a.wiktionary: print(build(a.epub,a.wiktionary,a.output,lambda p,m:print(m)))
    else: Path('biblical_names.json').write_text(json.dumps(extract(a.epub),ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__': main()
