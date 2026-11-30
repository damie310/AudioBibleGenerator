import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path


def migrate_audio(data, source, output, include_legacy=False, dry_run=False):
    """Move known chapter files only; never overwrite or infer a translation."""
    import re
    import os
    root = output / source.stem
    number = moved = conflicts = 0
    for section, books in data.items():
        for book, chapters in books.items():
            number += 1
            for name in (section, book):
                if name in ('.', '..') or any(c in name for c in '/\\:*?"<>|'):
                    raise ValueError(f'Unsafe folder name: {name}')
            target = root / section / f'{number:03} {book}'
            parents = [root / section]
            if include_legacy:
                parents.append(output / section)
            for parent in parents:
                if not parent.is_dir(): continue
                for folder in list(parent.iterdir()):
                    if not folder.is_dir() or folder.is_symlink(): continue
                    if folder.name != book and re.fullmatch(r'\d+ ' + re.escape(book), folder.name) is None: continue
                    for chapter in chapters:
                        n = int(chapter)
                        dest = target / f'{book} {n:03}.mp3'
                        for filename in dict.fromkeys([f'{book} {n:03}.mp3', f'{n:03}.mp3', f'{n}.mp3']):
                            old = folder / filename
                            if old == dest or not old.is_file() or old.is_symlink() or not old.stat().st_size: continue
                            if dest.exists():
                                conflicts += 1; print(f'Conflict (kept both): {old} -> {dest}'); continue
                            print(f'{"Would move" if dry_run else "Moving"}: {old} -> {dest}', flush=True)
                            if not dry_run:
                                target.mkdir(parents=True, exist_ok=True)
                                # Exclusive creation prevents overwriting even if another process creates the destination.
                                with old.open('rb') as src:
                                    with dest.open('xb') as dst:
                                        try:
                                            shutil.copyfileobj(src, dst)
                                            dst.flush(); os.fsync(dst.fileno())
                                        except BaseException:
                                            dst.close(); dest.unlink(); raise
                                old.unlink()
                            moved += 1
                    if not dry_run and folder != target:
                        try: folder.rmdir()
                        except OSError: pass
    print(f'Migration: {moved} {"planned" if dry_run else "moved"}, {conflicts} conflicts.', flush=True)


def main():
    p = argparse.ArgumentParser(description='Generate chapter MP3s locally using Kokoro.')
    p.add_argument('source', type=Path)
    p.add_argument('--book', action='append', help='Repeat to select multiple books')
    p.add_argument('--chapter', type=int)
    p.add_argument('--voice', default='am_michael')
    p.add_argument('--speed', type=float, default=0.80)
    p.add_argument('--output', type=Path, default=Path('audio_kokoro'))
    p.add_argument('--model', default='kokoro-v1.0.onnx')
    p.add_argument('--voices', default='voices-v1.0.bin')
    p.add_argument('--generate', action='store_true')
    p.add_argument('--migrate-legacy', action='store_true', help='Confirm unlabelled audio belongs to the selected translation')
    p.add_argument('--migration-preview', action='store_true')
    p.add_argument('--migrate-only', action='store_true')
    a = p.parse_args()
    if not 0.5 <= a.speed <= 2:
        p.error('Speed must be between 0.5 and 2.')
    if a.chapter is not None and not a.book:
        p.error('--chapter requires --book')
    if not a.voice.startswith(('a', 'b')):
        p.error('Choose an American or British English voice.')
    data = json.loads(a.source.read_text(encoding='utf-8-sig'))
    if a.generate or a.migrate_only or a.migration_preview:
        migrate_audio(data, a.source, a.output, a.migrate_legacy, a.migration_preview)
    if a.migrate_only or a.migration_preview: return
    jobs = []
    number = 0
    selected = {b.casefold() for b in a.book or []}
    available = {b.casefold() for books in data.values() for b in books}
    if selected - available:
        p.error('Unknown books: ' + ', '.join(sorted(selected - available)))
    for section, books in data.items():
        for book, chapters in books.items():
            number += 1
            if selected and book.casefold() not in selected:
                continue
            for chapter, text in sorted(chapters.items(), key=lambda x: int(x[0])):
                if a.chapter is not None and int(chapter) != a.chapter:
                    continue
                if not isinstance(text, str) or not text.strip():
                    raise ValueError(f'Empty or invalid text: {book} {chapter}')
                for name in (section, book):
                    if name in ('.', '..') or any(c in name for c in '/\\:*?"<>|'):
                        raise ValueError(f'Unsafe folder name: {name}')
                dest = a.output / a.source.stem / section / f'{number:03} {book}' / f'{book} {int(chapter):03}.mp3'
                jobs.append((book, chapter, text, dest))
    if not jobs:
        p.error('No matching chapters.')
    if a.generate:
        for book, chapter, text, dest in jobs:
            old = dest.with_name(f'{int(chapter):03}.mp3')
            if not dest.exists() and old.is_file() and old.stat().st_size > 0:
                old.rename(dest)
                print(f'Renamed {old.name} to {dest.name}')
    pending = [j for j in jobs if not (j[3].is_file() and j[3].stat().st_size > 0)]
    print(f'{len(jobs)} selected; {len(pending)} pending; {sum(len(j[2]) for j in pending):,} pending characters.')
    if not a.generate or not pending:
        return
    if not shutil.which('ffmpeg'):
        p.error('FFmpeg not found on PATH.')
    from kokoro_onnx import Kokoro
    import soundfile as sf
    tts = Kokoro(a.model, a.voices)
    lang = 'en-gb' if a.voice.startswith('b') else 'en-us'
    for i, (book, chapter, text, dest) in enumerate(pending, 1):
        print(f'[{i}/{len(pending)}] {book} {chapter}', flush=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            wav = Path(tmp) / 'chapter.wav'
            mp3 = Path(tmp) / 'chapter.mp3'
            samples, rate = tts.create(text, voice=a.voice, speed=a.speed, lang=lang)
            if len(samples) == 0:
                raise RuntimeError('Kokoro returned empty audio.')
            sf.write(wav, samples, rate, subtype='PCM_16')
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(wav), '-c:a', 'libmp3lame', '-b:a', '128k', '-metadata', f'title={book} {chapter}', '-metadata', f'album={book}', str(mp3)], check=True)
            mp3.replace(dest)
        print(f'Saved {dest}', flush=True)


def launch_gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import sys, threading, queue, os, signal
    root = tk.Tk()
    root.title('Kokoro Audio Bible Generator')
    root.geometry('900x760')
    base = Path(__file__).resolve().parent
    source = tk.StringVar(value=str(base / 'kjv.json'))
    output = tk.StringVar(value=str(base / 'audio_kokoro'))
    scope = tk.StringVar(value='Entire book')
    section, book, chapter = (tk.StringVar() for _ in range(3))
    voice = tk.StringVar(value='am_michael')
    speed = tk.StringVar(value='0.80')
    preview = tk.StringVar()
    data = {}
    proc = None
    events = queue.Queue()
    panel = ttk.Frame(root, padding=16)
    panel.pack(fill='both', expand=True)
    panel.columnconfigure(1, weight=1)
    def field(label, widget, row):
        ttk.Label(panel, text=label).grid(row=row, column=0, sticky='w', pady=5, padx=(0,12))
        widget.grid(row=row, column=1, sticky='ew', pady=5)
    def browse_source():
        path = filedialog.askopenfilename(initialdir=base, filetypes=[('Bible JSON','*.json')])
        if path:
            source.set(path); load()
    def browse_output():
        path = filedialog.askdirectory(initialdir=base)
        if path: output.set(path)
    field('Bible JSON', ttk.Entry(panel,textvariable=source),0)
    ttk.Button(panel,text='Browse',command=browse_source).grid(row=0,column=2)
    ttk.Button(panel,text='Reload books',command=lambda:load()).grid(row=1,column=2)
    field('Generate',ttk.Combobox(panel,textvariable=scope,values=['Entire Bible','Entire book','Multiple books','Individual chapter'],state='readonly'),1)
    sections = ttk.Combobox(panel,textvariable=section,state='readonly')
    books = ttk.Combobox(panel,textvariable=book,state='readonly')
    chapters = ttk.Combobox(panel,textvariable=chapter,state='readonly')
    field('Section',sections,2); field('Book',books,3); field('Chapter',chapters,4)
    field('Narrator',ttk.Combobox(panel,textvariable=voice,state='readonly',values=['am_michael','am_adam','am_onyx','bm_george','bm_daniel','bm_lewis','bm_fable','af_heart','af_bella','af_sarah','bf_emma','bf_isabella']),5)
    field('Speed (0.5–2.0)',ttk.Spinbox(panel,textvariable=speed,from_=0.5,to=2,increment=0.05),6)
    field('Output root',ttk.Entry(panel,textvariable=output),7)
    ttk.Button(panel,text='Browse',command=browse_output).grid(row=7,column=2)
    field('Command',ttk.Entry(panel,textvariable=preview,state='readonly'),8)
    multi = ttk.Frame(panel)
    multi.grid(row=9,column=0,columnspan=3,sticky='nsew',pady=(4,8))
    ttk.Label(multi,text='Select books across all sections (click to toggle)').pack(anchor='w')
    listframe = ttk.Frame(multi); listframe.pack(fill='both',expand=True)
    choices = tk.Listbox(listframe,selectmode='multiple',exportselection=False,height=7)
    scroll = ttk.Scrollbar(listframe,orient='vertical',command=choices.yview)
    choices.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y'); choices.pack(side='left',fill='both',expand=True)
    all_books = []
    selected_count = tk.StringVar(value='0 books selected')
    selection_buttons = ttk.Frame(multi); selection_buttons.pack(fill='x')
    ttk.Label(selection_buttons,textvariable=selected_count).pack(side='right')
    def select_all():
        choices.selection_set(0,'end'); update()
    def clear_all():
        choices.selection_clear(0,'end'); update()
    ttk.Button(selection_buttons,text='Select all',command=select_all).pack(side='left')
    ttk.Button(selection_buttons,text='Clear selection',command=clear_all).pack(side='left')
    destination = tk.StringVar()
    ttk.Label(panel,textvariable=destination,wraplength=780).grid(row=10,column=0,columnspan=3,sticky='w')
    def args():
        a=[sys.executable,str(Path(__file__).resolve()),source.get()]
        if scope.get()=='Multiple books':
            for i in choices.curselection(): a+=['--book',all_books[i]]
        elif scope.get()!='Entire Bible': a+=['--book',book.get()]
        if scope.get()=='Individual chapter': a+=['--chapter',chapter.get()]
        return a+['--voice',voice.get(),'--speed',speed.get(),'--output',output.get(),'--generate']
    def update(*_):
        selected_count.set(f'{len(choices.curselection())} books selected')
        if scope.get()=='Multiple books': multi.grid()
        else: multi.grid_remove()
        destination.set('Translation folder: ' + str(Path(output.get()) / Path(source.get()).stem))
        sections.configure(state='disabled' if scope.get() in ('Entire Bible','Multiple books') else 'readonly')
        books.configure(state='disabled' if scope.get() in ('Entire Bible','Multiple books') else 'readonly')
        chapters.configure(state='readonly' if scope.get()=='Individual chapter' else 'disabled')
        if scope.get()=='Multiple books' and not choices.curselection():
            preview.set('Select at least one book'); return
        preview.set('& '+' '.join("'"+x.replace("'","''")+"'" for x in args()))
    def choose_book(*_):
        vals=sorted(data.get(section.get(),{}).get(book.get(),{}),key=int)
        chapters.configure(values=vals); chapter.set(vals[0] if vals else ''); update()
    def choose_section(*_):
        vals=list(data.get(section.get(),{})); books.configure(values=vals)
        book.set(vals[0] if vals else ''); choose_book()
    def load():
        nonlocal data
        try:
            data=json.loads(Path(source.get()).read_text(encoding='utf-8-sig'))
            if not isinstance(data,dict) or not data: raise ValueError('Empty or invalid Bible JSON')
            all_books.clear(); choices.delete(0,'end')
            for sec, entries in data.items():
                for name in entries:
                    all_books.append(name); choices.insert('end',f'{len(all_books):03}  {name}  ({sec})')
            sections.configure(values=list(data)); section.set(next(iter(data))); choose_section()
        except Exception as e:
            all_books.clear(); choices.delete(0,'end')
            data={}; sections.configure(values=[]); section.set(''); choose_section()
            messagebox.showerror('Bible JSON',str(e))
    choices.bind('<<ListboxSelect>>',update)
    sections.bind('<<ComboboxSelected>>',choose_section)
    books.bind('<<ComboboxSelected>>',choose_book)
    for var in (source,output,scope,section,book,chapter,voice,speed): var.trace_add('write',update)
    def copy():
        root.clipboard_clear(); root.clipboard_append(preview.get())
    ttk.Button(panel,text='Copy',command=copy).grid(row=8,column=2)
    log=tk.Text(panel,height=6,wrap='word',state='disabled')
    log.grid(row=12,column=0,columnspan=3,sticky='nsew',pady=10)
    panel.rowconfigure(12,weight=1)
    def append(s):
        log.configure(state='normal'); log.insert('end',s); log.see('end'); log.configure(state='disabled')
    def confirm_legacy():
        current = json.loads(Path(source.get()).read_text(encoding='utf-8-sig'))
        if any((Path(output.get()) / sec).is_dir() for sec in current):
            return messagebox.askyesno('Identify existing audio',
                f'Unlabelled audio folders were found. Do ALL recordings in those folders belong to {Path(source.get()).stem}?\n\nYes: migrate automatically. No: leave them untouched.')
        return False
    def migrate_button():
        if proc is not None: return
        try:
            current = json.loads(Path(source.get()).read_text(encoding='utf-8-sig'))
            legacy = confirm_legacy()
            import io, contextlib
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                migrate_audio(current, Path(source.get()), Path(output.get()), legacy, True)
            append(buffer.getvalue())
            if messagebox.askyesno('Migration preview','Review the planned moves in the log. Proceed with migration?'):
                with contextlib.redirect_stdout(buffer := io.StringIO()):
                    migrate_audio(current, Path(source.get()), Path(output.get()), legacy)
                append(buffer.getvalue())
        except Exception as e: messagebox.showerror('Migration',str(e))
    def start():
        nonlocal proc
        try:
            if not Path(source.get()).is_file(): raise ValueError('Select a Bible JSON file.')
            if not 0.5<=float(speed.get())<=2: raise ValueError('Speed must be between 0.5 and 2.')
            if scope.get()=='Multiple books' and not choices.curselection(): raise ValueError('Select at least one book.')
            if scope.get() in ('Entire book','Individual chapter') and not book.get(): raise ValueError('Select a book.')
            if scope.get()=='Individual chapter' and not chapter.get(): raise ValueError('Select a chapter.')
            if not output.get().strip(): raise ValueError('Select an output folder.')
            cmd=args(); cmd.insert(1,'-u')
            if confirm_legacy(): cmd.append('--migrate-legacy')
            proc=subprocess.Popen(cmd,cwd=base,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env={**os.environ,'PYTHONIOENCODING':'utf-8'},creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0,start_new_session=os.name!='nt')
        except Exception as e: messagebox.showerror('Generation',str(e)); return
        start_btn.configure(state='disabled'); stop_btn.configure(state='normal'); append('\nStarting generation…\n')
        def worker(p):
            for line in p.stdout: events.put(('line',line))
            events.put(('done',p.wait()))
        threading.Thread(target=worker,args=(proc,),daemon=True).start()
    def stop():
        if proc and proc.poll() is None:
            try:
                if os.name=='nt': proc.send_signal(signal.CTRL_BREAK_EVENT)
                else: os.killpg(proc.pid,signal.SIGINT)
            except OSError: proc.terminate()
            stop_btn.configure(state='disabled'); append('\nStop requested. Completed chapters are preserved.\n')
    def poll():
        nonlocal proc
        while True:
            try: kind,value=events.get_nowait()
            except queue.Empty: break
            if kind=='line': append(value)
            else:
                append(f'\nProcess ended (exit code {value}).\n'); proc=None
                start_btn.configure(state='normal'); stop_btn.configure(state='disabled')
        root.after(100,poll)
    buttons=ttk.Frame(panel); buttons.grid(row=11,column=0,columnspan=3,sticky='ew',pady=8)
    start_btn=ttk.Button(buttons,text='Start generation',command=start); start_btn.pack(side='left')
    stop_btn=ttk.Button(buttons,text='Stop',command=stop,state='disabled'); stop_btn.pack(side='left',padx=8)
    ttk.Button(buttons,text='Migrate existing audio',command=migrate_button).pack(side='left',padx=8)
    def close():
        if proc and proc.poll() is None:
            messagebox.showinfo('Generation running','Stop generation and wait for it to finish before closing.'); return
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    if Path(source.get()).is_file(): load()
    update(); poll(); root.mainloop()


if __name__ == '__main__':
    try:
        import sys
        if len(sys.argv) == 1 or sys.argv[1:] == ['--gui']:
            launch_gui()
        else:
            main()
    except KeyboardInterrupt:
        print('\nStopped. Run again to resume.')
