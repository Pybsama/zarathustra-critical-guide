# Zarathustra Critical Guide

[English](README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

Eine vollständige chinesische, englische und deutsche Tiefenlektüre von Friedrich Nietzsches *Also sprach Zarathustra*, die genaue Szenenlektüre, konkurrierende Deutungen, transparente Quellenarbeit und den ethischen Druck des Werks auf seine eigene Lehre verbindet.

## Lesen und herunterladen

| Ausgabe | Vollständiges Markdown | Durchsuchbares PDF |
|---|---|---|
| 简体中文 | [完整解析](editions/zh-CN/complete-analysis.md) | [PDF](pdf/zarathustra-analysis-zh.pdf) |
| English | [Complete critical guide](editions/en/complete-analysis.md) | [PDF](pdf/zarathustra-analysis-en.pdf) |
| Deutsch | [Vollständige Tiefenlektüre](editions/de/complete-analysis.md) | [PDF](pdf/zarathustra-analyse-de.pdf) |

Jede Ausgabe behandelt die zehn Abschnitte der Vorrede, sämtliche Kapitel der Teile I–IV, drei synthetische Studien, den Schluss und fünf Anhänge: Terminologie, Streitfragen, einen Index aller neunzig Einheiten, neunzehn umstrittene Schlüsselstellen und eine Auswahlbibliographie.

## Leitthese

> Zarathustra lehrt die Selbstüberwindung; *Also sprach Zarathustra* zwingt jedoch zuerst den Lehrer, sich selbst zu überwinden.

Diese These ist eine zu prüfende Leitlinie und kein vorab garantierter Generalschlüssel. Die Untersuchung verfolgt, wie die Handlung sie stützt, wie spätere Szenen ihr widersprechen und weshalb der Schluss Zarathustra noch immer nicht als vollendeten Lehrer bestätigt. Aussagen Zarathustras, des Erzählers, der Tiere, des Zwergs und der höheren Menschen werden deshalb nicht unterschiedslos Nietzsche zugeschrieben.

## Kritisches Verfahren

- Szenen, Sprecher, Handlungen und Folgen haben Vorrang vor isolierten Lehrsätzen.
- Zentrale Thesen werden mit einer starken Gegendeutung und ihrer Grenze geprüft.
- Der deutsche Wortlaut wird dort kontrolliert, wo eine Deutung von ihm abhängt.
- Hierarchie, Antiegalitarismus, Geschlecht, Behinderung, Opferlogik und spätere Vereinnahmung werden nicht beschönigt.
- [Argumentationskarte](shared/argument-map.md), [dreisprachiges Glossar](shared/trilingual-glossary.md), [Überschriftenkonkordanz](shared/heading-crosswalk.csv), [Bibliographie](shared/bibliography.md) und [Quellenrichtlinie](shared/source-policy.md) halten die Ausgaben zusammen.

Die englische und die deutsche Fassung sind eigenständige, idiomatische Neufassungen derselben festgeschriebenen Argumentation, keine Satz-für-Satz-Rückübersetzungen. Szenen, argumentative Funktionen, Gegenbelege und Quellengrenzen bleiben gleich; Syntax und Ausdruck dürfen sprachgerecht abweichen.

## Quellen und Rechte

Nietzsches deutscher Text wird in diesem Projekt als gemeinfreier Text behandelt und über ausgewiesene Text- und Forschungsressourcen geprüft. Der Schutzstatus kann je nach Rechtsordnung abweichen. Auch macht die Gemeinfreiheit des Grundtextes eine moderne Oberfläche, einen kritischen Apparat, eine Einleitung oder Übersetzung nicht automatisch gemeinfrei.

Keine moderne veröffentlichte Übersetzung dient diesem Projekt als Grundtext. Die kurzen Arbeitsübersetzungen wurden für das Projekt aus dem Deutschen erarbeitet; der englische Schlüsselstellenanhang wurde nach einer unabhängigen Neuübersetzung zusätzlich auf kumulative Formulierungsüberschneidungen geprüft. Kurze, grammatisch stark festgelegte Wendungen können weiterhin mit geläufigem Englisch übereinstimmen, doch eine moderne Übersetzung wird nicht stillschweigend als Projekttext übernommen. Neuere Forschung wird zitiert, zusammengefasst oder verlinkt und bleibt ihren eigenen Bedingungen unterworfen. Näheres regelt die [Quellen- und Rechterichtlinie](shared/source-policy.md).

## Lizenz und Namensnennung

Die ursprünglichen Kommentare, Arbeitsübersetzungen, das Glossar, die Argumentationskarte, die Konkordanz und die Dokumentation stehen unter [CC BY-SA 4.0 International](LICENSE). Diese Lizenz erfasst keine fremde Forschung, modernen Ausgaben oder Übersetzungen, externen Websites, Schriftarten oder sonstigen Materialien, an denen das Projekt keine Rechte besitzt.

Empfohlene Namensnennung:

> Pybsama, *Zarathustra Critical Guide*, Version 1.0.0, CC BY-SA 4.0, <https://github.com/Pybsama/zarathustra-critical-guide>. Änderungen: [Änderungen beschreiben].

## KI-unterstützter redaktioneller Arbeitsprozess

Rechercheunterstützung, Entwürfe, sprachspezifische Neufassungen, Quellenkontrollen, Redaktion, Tests und PDF-Herstellung entstanden in einem von der Projektleitung gesteuerten KI-unterstützten Arbeitsprozess. Pybsama bestimmte Umfang und Deutungsarchitektur, wählte die Argumente aus, legte sie fest, setzte Quellen- und Lizenzgrenzen, prüfte die Ausgaben und verantwortet die Veröffentlichung. Die englische und deutsche Fassung sind Projektausgaben; sie erheben weder den Anspruch einer KI-freien Übersetzung noch den einer kommerziell publizierten Fachübersetzung.

## Neu bauen und prüfen

Python 3.12 oder neuer ist erforderlich. Benötigt werden:

```bash
python3 -m pip install reportlab pypdf
```

Die PDF-Konfiguration verwendet standardmäßig Songti und Times New Roman aus dem macOS-Verzeichnis `/System/Library/Fonts/Supplemental/`. Auf anderen Systemen müssen die Schriftpfade und bei TTC-Dateien der jeweilige Subfont-Index in `scripts/build_pdf.py` angepasst werden.

```bash
python3 scripts/assemble_editions.py --root .
python3 scripts/validate_editions.py --root .
python3 -m unittest discover -s tests -v

python3 scripts/build_pdf.py --language zh-CN
python3 scripts/build_pdf.py --language en
python3 scripts/build_pdf.py --language de
python3 scripts/verify_pdfs.py --root .
```

Poppler ist optional und wird nur zur unabhängigen Metadatenkontrolle und visuellen Stichprobe verwendet.

## Zitation und Stand

[CITATION.cff](CITATION.cff) enthält maschinenlesbare Zitationsdaten. Die erste synchronisierte Ausgabe ist **v1.0.0** vom 30. Juli 2026. Reproduzierbare Prüfsummen stehen in [checksums.txt](checksums.txt).
