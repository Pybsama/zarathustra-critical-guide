# Zarathustra Critical Guide

[English](README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

A complete trilingual critical guide to Friedrich Nietzsche's *Thus Spoke Zarathustra*, built around close reading, competing interpretations, source transparency, and the ethical pressure exerted by the work's own scenes.

## Read or download

| Edition | Complete Markdown | Searchable PDF |
|---|---|---|
| 简体中文 | [完整解析](editions/zh-CN/complete-analysis.md) | [PDF](pdf/zarathustra-analysis-zh.pdf) |
| English | [Complete critical guide](editions/en/complete-analysis.md) | [PDF](pdf/zarathustra-analysis-en.pdf) |
| Deutsch | [Vollständige Tiefenlektüre](editions/de/complete-analysis.md) | [PDF](pdf/zarathustra-analyse-de.pdf) |

Each edition covers the ten sections of the Prologue, every chapter of Parts I–IV, three synthetic studies, a conclusion, and five appendices: terminology, disputes, a ninety-unit chapter index, nineteen contested passages, and a selected bibliography.

## Central thesis

> Zarathustra teaches self-overcoming, but *Thus Spoke Zarathustra* first compels the teacher to overcome himself.

This is a guiding claim, not a master key guaranteed in advance. The guide follows how the plot supports it, how later scenes resist it, and why the ending still does not certify Zarathustra as a completed teacher. Statements by Zarathustra, the narrator, the animals, the dwarf, and the higher humans are therefore kept distinct from claims attributable to Nietzsche.

## Critical method

- Close reading takes precedence over extracting isolated slogans.
- A strong counter-reading and a stated limitation accompany central claims.
- Original German wording is checked where an interpretation depends on it.
- Ethical and political objections—including hierarchy, anti-egalitarianism, gender, disability, sacrifice, and later appropriation—are not softened away.
- Shared heading IDs, an [argument map](shared/argument-map.md), a [trilingual glossary](shared/trilingual-glossary.md), a [bibliography](shared/bibliography.md), and a [source policy](shared/source-policy.md) keep the editions aligned.

The English and German books are natural, language-specific rewritings of the same frozen argument, not sentence-by-sentence back-translations. They preserve the same scenes, argumentative functions, counterevidence, and source boundaries while allowing idiom and syntax to differ.

## Sources and rights

Nietzsche's German text is treated as public domain for this project and is consulted through identified textual and scholarly resources. Public-domain status can vary by jurisdiction, and a modern interface, critical apparatus, introduction, or translation does not become public domain merely because the underlying text is.

No modern published translation serves as this project’s base text. Its short working renderings were prepared for this project from the German; the English key-passage appendix was additionally checked for cumulative phrase overlap after an independent redrafting pass. Brief, strongly constrained formulations may still converge with familiar English, but a modern translation is not silently incorporated as project text. Modern scholarship is cited, summarized, or linked and remains under its own terms. See the [full source and rights policy](shared/source-policy.md).

## License and attribution

Original project commentary, working translations, glossary, argument map, crosswalk, and documentation are licensed under the [Creative Commons Attribution-ShareAlike 4.0 International License](LICENSE). The license does not cover third-party scholarship, modern editions or translations, external websites, fonts, or other material the project does not own.

Suggested attribution:

> Pybsama, *Zarathustra Critical Guide*, version 1.0.0, CC BY-SA 4.0, <https://github.com/Pybsama/zarathustra-critical-guide>. Changes: [describe your changes].

## AI-assisted editorial workflow

Research support, drafting, cross-language rewriting, source checks, editing, testing, and PDF production used a maintainer-directed AI-assisted workflow. Pybsama set the scope and interpretive architecture, selected and froze the arguments, established the source and licensing boundaries, reviewed the editions, and is responsible for this release. The English and German texts are project editions, not claims of AI-free translation or professionally published commercial translations.

## Rebuild and verify

Python 3.12 or later is required. Install the two non-standard dependencies:

```bash
python3 -m pip install reportlab pypdf
```

The supplied PDF configuration uses macOS Songti and Times New Roman files under `/System/Library/Fonts/Supplemental/`. On another platform, update the font paths and, for a TTC font, the relevant subfont index in `scripts/build_pdf.py`.

```bash
python3 scripts/assemble_editions.py --root .
python3 scripts/validate_editions.py --root .
python3 -m unittest discover -s tests -v

python3 scripts/build_pdf.py --language zh-CN
python3 scripts/build_pdf.py --language en
python3 scripts/build_pdf.py --language de
python3 scripts/verify_pdfs.py --root .
```

Poppler is optional and is used only for independent PDF metadata and rendered-page inspection.

## Citation and status

Machine-readable citation metadata is in [CITATION.cff](CITATION.cff). The synchronized initial release is **v1.0.0**, dated 30 July 2026. Reproducible hashes are recorded in [checksums.txt](checksums.txt).
