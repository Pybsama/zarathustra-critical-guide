# Contributing

Contributions are welcome when they preserve the project's trilingual argument contract, source boundaries, and language-native quality.

## Before opening a change

1. Identify the stable heading ID in `shared/heading-crosswalk.csv`.
2. State whether the change affects wording only, evidence, a central claim, a counter-reading, a limitation, terminology, or a source.
3. If an argument changes, update all affected language editions and the corresponding record in `shared/argument-map.md`.
4. If a source term changes, check `shared/trilingual-glossary.md` and all three editions rather than replacing occurrences mechanically.

Do not reorder, add, or remove heading IDs in only one language. A genuinely new analytical unit requires a coordinated three-language crosswalk change.

## Language and editorial standards

- Chinese, English, and German prose must read naturally in its own language.
- Do not imitate Nietzsche's prophetic voice in analytical prose.
- Keep author, narrator, character, animal, and later-reception claims distinct.
- Preserve the strongest reasonable counter-reading and the stated limitation of a claim.
- Do not soften politically or ethically difficult passages merely to make Nietzsche easier to defend.
- Substantive language changes require review by a reader competent in that language.

## Sources and copyright

- Prefer checkable primary-text locators and the bibliography's identified scholarly records.
- Quote only what a specific linguistic or interpretive point requires.
- Do not copy long passages from modern translations, scholarship, abstracts, or edition introductions.
- Treat linked external material as linked, not relicensed.
- Mark project working translations as such and retain any meaningful ambiguity or recorded trade-off.

Read `shared/source-policy.md` before changing quotations, translations, licensing language, or source metadata.

## Validation

Install Python 3.12 or later, ReportLab, and pypdf, then run:

```bash
python3 scripts/assemble_editions.py --root .
python3 scripts/validate_editions.py --root .
python3 -m unittest discover -s tests -v
python3 scripts/verify_pdfs.py --root .
python3 scripts/verify_public_tree.py --root .
```

Reassembly must leave the tracked aggregate editions unchanged. If a PDF source changes, rebuild and visually inspect the affected PDF before updating its checksum and release metadata.

## Attribution and AI assistance

Contributors must identify modifications and preserve required CC BY-SA 4.0 attribution. Materially AI-assisted changes should be reviewed for source accuracy, language quality, argument completeness, and copyright boundaries; a model name is not a substitute for editorial responsibility.
