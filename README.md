# Kokoro Audio Bible Generator

Generate chapter-by-chapter MP3 audio Bibles locally using Kokoro ONNX. Includes a Tkinter desktop interface and command-line mode. No paid TTS API is required after installing dependencies and downloading models.

## Features

- Optional direct IPA pronunciation overrides, dictionary selection and name audio preview.
- Bible PDF/EPUB conversion and a separate Wiktionary/Webb IPA dictionary builder.

- Select an entire Bible, one book, multiple books, or one chapter.
- Load book and chapter names from your own Bible JSON.
- American and British English voices; default `am_michael` at 0.80 speed.
- Translation-specific output folders and numbered book folders in JSON order.
- Chapter filenames, MP3 title and album metadata, and skipping existing nonempty recordings.
- Migration preview, legacy audio migration, command copying, and generation log.

## Installation (Windows)

1. Install [Python](https://www.python.org/downloads/) (Python 3.11 is a suggested starting point). Select **Add Python to PATH** and include Tcl/Tk during installation.
2. Download or clone this repository and open its folder in PowerShell or VS Code.
3. Create an environment and install dependencies:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The examples below use `python`; activate the environment with `.\.venv\Scripts\Activate.ps1`, or substitute `.venv\Scripts\python.exe` for `python` if activation is blocked.

4. Install FFmpeg:

```powershell
winget install --id Gyan.FFmpeg -e
```

Restart your terminal and verify `ffmpeg -version` and `python -m tkinter` work.

5. Download `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the [Kokoro ONNX model-files release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1). Place both files next to `kokoro_bible.py`. Keep their filenames unchanged for GUI use.
6. The included `kjv.json` is ready to use. It contains 80 books and 1,362 chapters, including the Apocrypha. You may also supply your own compatible JSON file.

### Linux and macOS

Install Python, Tkinter and FFmpeg using your system package manager. On Debian/Ubuntu, for example, `sudo apt install python3-venv python3-tk ffmpeg`. On macOS, Homebrew can install FFmpeg (`brew install ffmpeg`); use a Python installation with Tk support. Create an environment with `python3 -m venv .venv`, activate it with `source .venv/bin/activate`, then run `python -m pip install -r requirements.txt`. Download the same model files. Platform compatibility depends on the installed ONNX and audio dependencies; these platforms have not been tested here.

## Bible JSON format

Use UTF-8 JSON with sections containing books, books containing numeric chapter keys, and chapters containing plain text strings. Example (excerpts only):

```json
{
  "Old Testament": {
    "Genesis": {"1": "In the beginning God created the heaven and the earth."}
  },
  "New Testament": {
    "John": {"1": "In the beginning was the Word."}
  }
}
```

Include an `Apocrypha` section if desired. Preserve the intended section and book order in the JSON. Use unique book names and filesystem-safe names. If your source stores verses as arrays, join each chapter's verses with spaces and group books into sections first. The bundled `kjv.json` contains the KJV with Apocrypha and can be used directly. Use only translations you have permission to use. The current narrator configuration supports English, not Hebrew or Arabic, and does not reproduce historical pronunciation.

## Desktop interface

From the repository directory run:

```powershell
python kokoro_bible.py
```

The default source is the bundled `kjv.json`. Browse to another compatible JSON to switch translations. Use Browse or Reload books to populate the selectors. Choose Entire Bible, Entire book, Multiple books (click to toggle, or Select all/Clear selection), or Individual chapter. Choose a narrator and speed (0.5–2.0), select an output root, then click Start generation. The log reports progress. Stop requests interruption; completed chapters are retained. Copy copies the generated PowerShell command. Legacy migration confirmation is separate from the copied command.

## Command-line examples

Run from the repository directory. Preview selection without generating:

```powershell
python kokoro_bible.py kjv.json
```

Generate the entire Bible, one book, multiple books, or one chapter:

```powershell
python kokoro_bible.py kjv.json --generate
python kokoro_bible.py kjv.json --book "Genesis" --generate
python kokoro_bible.py kjv.json --book "Genesis" --book "Exodus" --generate
python kokoro_bible.py kjv.json --book "Genesis" --chapter 1 --generate
python kokoro_bible.py kjv.json --voice bm_george --speed 0.9 --output audio_kokoro --generate
```

Book names must match the JSON (case-insensitive). Run `python kokoro_bible.py --help` for all flags, including `--model`, `--voices`, `--migrate-legacy`, `--migration-preview`, and `--migrate-only`. A chapter filter applies to all selected books.

## Output organization

```text
audio_kokoro/
  kjv/
    Old Testament/
      001 Genesis/
        Genesis 001.mp3
      002 Exodus/
  nrsvue/
    Old Testament/
      001 Genesis/
```

The translation folder is the JSON filename without its extension. Use distinct filenames for distinct translations. Book numbering follows JSON insertion order across sections, even when generating only selected books. Section folder names themselves are not numbered. Existing nonempty MP3s are skipped, even if you change voice or speed; use another output root for a different narration or back up and remove the recordings you wish to regenerate.

## Migrating existing audio

Back up your recordings first. Migration recognizes known book folders and chapter MP3 filenames. It automatically reorganizes recordings already inside the selected translation folder when generation starts. For old unlabelled section folders directly under the output root, the GUI asks whether all recordings belong to the selected translation. Answer Yes only if you are certain. Mixed translations must be separated manually first.

Use **Migrate existing audio** to review planned moves in the log and confirm without synthesizing audio. Conflicting files are kept rather than overwritten; empty old book folders may be removed. Unknown files remain untouched.

```powershell
python kokoro_bible.py nrsvue.json --migrate-legacy --migration-preview
python kokoro_bible.py nrsvue.json --migrate-legacy --migrate-only
python kokoro_bible.py nrsvue.json --migrate-legacy --generate
```

The CLI flag `--migrate-legacy` asserts that the unlabelled files belong to the selected translation. Omit it to restrict migration to the translation-specific folder. Preview mode never generates audio.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| No matching chapters / Unknown books | Reload JSON and use the exact book and chapter names. |
| FFmpeg not found | Install FFmpeg, restart terminal, check PATH. |
| Missing model or voices | Verify filenames and working directory; GUI expects models next to the script. |
| No module named kokoro_onnx or soundfile | Install requirements using the same Python interpreter. |
| Tkinter unavailable | Install Python with Tcl/Tk support. |
| Chapters skipped | Existing nonempty files are treated as complete; use a fresh output root if needed. |
| Migration conflicts | Inspect the log and resolve duplicates manually after backing up. |

## Publishing and licensing

The repository excludes model binaries, generated recordings, and private Bible JSON files via `.gitignore`. Do not force-add copyrighted translations or study Bible publications. The bundled `kjv.json` is a user-supplied digital KJV transcription, reformatted without intentional wording changes; it is not proofread against a printed edition. The historical KJV text is generally public domain in the United States, but the provenance and redistribution rights of this specific digital transcription have not been independently verified. Confirm those rights before publishing; if uncertain, remove `kjv.json` and its exception in `.gitignore`. Check local rights before redistributing Bible text or audio; the KJV has special rights considerations in the UK. Third-party models and dependencies retain their own licenses. See [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx), [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), and [FFmpeg](https://ffmpeg.org/).

The included MIT license is a proposed license for the program code; replace the copyright placeholder with your name or GitHub username before publishing if you choose to adopt it.

## Verification

The packaged script has been checked for Python syntax and the example JSON can be used for a command-line selection dry run. Actual speech synthesis and desktop GUI behavior have not been verified in this packaging environment.

## Convert a Bible PDF or EPUB to JSON

Install the updated requirements first (`python -m pip install -r requirements.txt`). The converter does not require Kokoro models or FFmpeg. Launch its separate desktop interface:

```powershell
python bible_converter.py
```

Browse to a PDF or EPUB, choose a JSON destination, and click **Convert and preview**. Inspect the book counts and text samples, then confirm saving. Load the resulting JSON in `kokoro_bible.py`. Existing JSON files are not overwritten without confirmation.

Command-line examples:

```powershell
python bible_converter.py "Bible.epub" -o my_bible.json
python bible_converter.py "Bible.pdf" --preview
python bible_converter.py "Bible.pdf" -o my_bible.json --bare-chapters
python bible_converter.py "SBL Study Bible.epub" --sbl -o nrsvue.json
```

Generic extraction recognizes English book headings and explicit `Chapter 1` or `Genesis 1` headings on separate lines. `--bare-chapters` additionally recognizes standalone numbers, which can confuse page numbers with chapters. EPUB files are read in spine order; PDF files use their embedded text layer. The SBL option uses a separate layout-specific extractor. Use `--overwrite` only when intentionally replacing a JSON file.

**Limitations:** This is a best-effort converter, not a universal Bible parser. Scanned PDFs need external OCR; DRM-protected files are unsupported. Multi-column PDFs, tables of contents, verse markers, footnotes, commentary, unusual book names and chapter headings may cause omissions or unwanted text. Generic extraction does not reliably remove verse numbers or distinguish commentary. It warns about internal chapter gaps but cannot certify completeness. Review all books and chapters against the source before generating audio. Book names are normalized to English names and grouped by testament; original order within each section is retained. Only convert and redistribute texts you have permission to use.

### Converter button

Select the source and output paths, then click **Convert and preview** above the scrollable preview area. Confirm the save prompt to write the JSON file. A completion dialog displays the saved path.


## IPA pronunciation support

The expanded `pronunciation_ipa.json` contains 7,594 entries: 828 original Wiktionary-derived pronunciations and 6,766 additional pronunciations converted from Steven Webb’s *Easy Bible Names Pronunciation Guide*. This covers the extracted headword list, not necessarily every spelling in every Bible translation. The generator selects this file by default when present. In the desktop interface, select an IPA JSON file, enable or disable custom pronunciations, and enter a name to preview its audio. The default voice remains `am_michael` at speed 0.80. The preview produces `pronunciation_preview.wav` (opens automatically on Windows).

```powershell
python kokoro_bible.py --preview-name Nebuchadnezzar
python kokoro_bible.py kjv.json --book Genesis --ipa pronunciation_ipa.json --generate
python kokoro_bible.py kjv.json --no-ipa --generate
```

The dictionary format is a UTF-8 JSON object mapping exact spellings to IPA strings, for example:

```json
{"Aaron": "ˈɛɹən", "God": "ɡɑd", "Lord": "lɔɹd"}
```

The program adapts common IPA notation to Kokoro phonemes and uses case-sensitive whole-name matching. Ordinary text and unmatched names use the normal tokenizer. GOD and LORD typography is normalized for speech. IPA adaptation is approximate; unsupported symbols may fall back to normal pronunciation when the tokenizer exposes its vocabulary. Some Wiktionary entries refer to unrelated homographs or other accents. Preview names before generating a whole Bible. Existing audio is not regenerated automatically; use a new output root.

## Build or expand the IPA dictionary

Run `python build_ipa.py` to open the separate Tkinter builder. Select your own copy of Webb’s *Easy Bible Names Pronunciation Guide* EPUB, select or download the English Wiktionary JSONL/JSONL.GZ database, select an output folder, and generate the dictionary. The download can be several gigabytes; the default URL may change. If necessary obtain the database from https://kaikki.org/dictionary/English/ and browse to it locally. The builder expects the specific Webb EPUB layout, not arbitrary pronunciation books.

```powershell
python build_ipa.py "guide.epub" "kaikki.org-dictionary-English.jsonl.gz" --output dictionaries/pronunciation_ipa.json
```

The builder prefers Wiktionary matches, then converts the guide's respellings into approximate rhotic American English IPA. Review `review_names.json` and `missing_names.json`; `webb_fallback_ipa.json` contains converted entries, `biblical_names.json` lists extracted headwords, and `ipa_sources.json` records source candidates or conversion flags. Output files with the same names are replaced by the builder; use a separate folder to preserve earlier versions. Select the new dictionary in the audio generator. The expanded dictionary contains 7,594 entries, with 125 flagged for manual review and zero unresolved headwords in the expansion report. These counts describe the supplied expansion, not a guarantee that rerunning the builder with another database revision will reproduce them.

## JPS 1917 PDF converter

For the specific two-column JPS 1917 PDF layout used in development:

```powershell
python convert_jps1917.py JPS_1917.pdf -o jps1917.json
```

This checks the expected 39 books and 929 chapters in Jewish book order, using the `Old Testament` section key for compatibility. It is layout-specific and not a universal JPS parser. Verify text, verse order and footnote removal against your copy. The source PDF is not included.

## Expanded pronunciation dictionary

| Category | Entries |
| --- | ---: |
| Original Wiktionary-derived entries | 828 |
| Webb-derived IPA additions | 6,766 |
| Total | 7,594 |
| Flagged for manual review (included in total) | 125 |
| Unresolved headwords in expansion report | 0 |

To upgrade an existing installation, replace `pronunciation_ipa.json` with the expanded file in the same directory as `kokoro_bible.py`. No code changes or new database download are required. Enable IPA in the GUI and preview names before generating chapters. Use a new output directory to regenerate existing recordings.

Optional companion files from the expansion:

- `webb_fallback_ipa.json`: the 6,766 guide-derived additions.
- `review_names.json`: 125 entries flagged for manual review.
- `missing_names.json`: empty list of unresolved headwords.
- `ipa_sources.json`: original Wiktionary source/candidate records; it does not document all Webb-derived additions.

Coverage is not the same as accuracy. The guide-derived IPA is approximate, and individual pronunciations, homographs, stress placement and Kokoro audio compatibility have not been comprehensively verified. The companion files are not required to run the narrator.

## Pronunciation data attribution and redistribution

`ipa_sources.json` is the supplied Wiktionary candidate/source record. See [Wiktionary copyright terms](https://en.wiktionary.org/wiki/Wiktionary:Copyrights) and [Kaikki](https://kaikki.org/) for source and licensing information. Wiktionary text is generally CC BY-SA; retain attribution and applicable share-alike terms when redistributing derived data. The MIT code license does not cover third-party data. The exact database revision and provenance of every selected entry have not been independently verified. Before public upload, confirm redistribution rights for the supplied dictionary and KJV transcription; if uncertain, omit them and generate locally. Do not publish the Webb EPUB, SBL EPUB, full database, or guide-derived data without appropriate rights. No source EPUBs, model weights, or generated recordings are included.

For public GitHub distribution, keep the expanded Webb-derived dictionary and its companion data local unless you have appropriate redistribution permission. Users can generate their own dictionary from a lawfully obtained guide and the Wiktionary database.
