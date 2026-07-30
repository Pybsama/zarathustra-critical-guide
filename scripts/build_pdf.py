#!/usr/bin/env python3
"""Build polished, searchable PDFs for the Chinese, English, and German editions."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents
from pypdf import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class BookConfig:
    language: str
    title: str
    subject: str
    running_head: str
    body_font_path: Path
    bold_font_path: Path
    body_subfont_index: int | None
    bold_subfont_index: int | None
    cjk: bool
    toc_heading: str
    completed_prefix: str


BOOKS = {
    "zh-CN": BookConfig(
        "zh-CN",
        "查拉图斯特拉解析",
        "《查拉图斯特拉如是说》批判性深度解析",
        "查拉图斯特拉解析",
        Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
        Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
        6,
        1,
        True,
        "目录",
        "完成稿日期",
    ),
    "en": BookConfig(
        "en",
        "Thus Spoke Zarathustra: A Critical Deep Reading",
        "A complete critical guide to Nietzsche's Thus Spoke Zarathustra",
        "Thus Spoke Zarathustra",
        Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
        Path("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf"),
        None,
        None,
        False,
        "Contents",
        "Completed",
    ),
    "de": BookConfig(
        "de",
        "Also sprach Zarathustra: Eine kritische Tiefenlektüre",
        "Eine vollständige kritische Lektüre von Nietzsches Also sprach Zarathustra",
        "Also sprach Zarathustra",
        Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
        Path("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf"),
        None,
        None,
        False,
        "Inhalt",
        "Abgeschlossen",
    ),
}

def load_default_outputs(root: Path = PROJECT_ROOT) -> dict[str, Path]:
    manifest_path = root / "shared" / "edition-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    output_names = manifest.get("pdf_outputs")
    if not isinstance(output_names, dict):
        raise ValueError(f"Missing pdf_outputs mapping in {manifest_path}")
    missing = sorted(set(BOOKS) - set(output_names))
    unexpected = sorted(set(output_names) - set(BOOKS))
    if missing or unexpected:
        raise ValueError(
            "PDF output languages do not match book configurations: "
            f"missing={missing}, unexpected={unexpected}"
        )
    return {
        language: root / "pdf" / str(output_names[language])
        for language in BOOKS
    }


DEFAULT_OUTPUTS = load_default_outputs()


@dataclass(frozen=True)
class FontSet:
    body: str
    bold: str
    head: str
    light: str


INK = colors.HexColor("#202429")
MUTED = colors.HexColor("#6D7278")
ACCENT = colors.HexColor("#735142")
RULE = colors.HexColor("#CFC9BF")
PAPER_TINT = colors.HexColor("#F5F2EC")
TABLE_HEADER = colors.HexColor("#EAE4DA")
TABLE_ALT = colors.HexColor("#FAF8F4")


def get_book_config(language: str) -> BookConfig:
    try:
        return BOOKS[language]
    except KeyError as exception:
        raise ValueError(f"Unsupported language: {language}") from exception


def _register_font(
    name: str, path: Path, subfont_index: int | None = None
) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"Required font not found: {path}")
    if name in pdfmetrics.getRegisteredFontNames():
        return
    arguments = {}
    if subfont_index is not None:
        arguments["subfontIndex"] = subfont_index
    pdfmetrics.registerFont(TTFont(name, str(path), **arguments))


def _font_identity(path: Path, subfont_index: int | None) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Required font not found: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    digest.update(f":{subfont_index}".encode("ascii"))
    return digest.hexdigest()[:12]


def register_fonts(config: BookConfig) -> FontSet:
    suffix = config.language.replace("-", "_")
    body_identity = _font_identity(
        config.body_font_path, config.body_subfont_index
    )
    bold_identity = _font_identity(
        config.bold_font_path, config.bold_subfont_index
    )
    fonts = FontSet(
        body=f"ZaraBody_{suffix}_{body_identity}",
        bold=f"ZaraBold_{suffix}_{bold_identity}",
        head=f"ZaraBold_{suffix}_{bold_identity}",
        light=f"ZaraBody_{suffix}_{body_identity}",
    )
    _register_font(fonts.body, config.body_font_path, config.body_subfont_index)
    _register_font(fonts.bold, config.bold_font_path, config.bold_subfont_index)
    pdfmetrics.registerFontFamily(
        fonts.body,
        normal=fonts.body,
        bold=fonts.bold,
        italic=fonts.body,
        boldItalic=fonts.bold,
    )
    return fonts


def make_styles(
    config: BookConfig, fonts: FontSet
) -> dict[str, ParagraphStyle]:
    wrap = "CJK" if config.cjk else None
    body_size = 10.4 if config.cjk else 10.2
    body_leading = 17.2 if config.cjk else 15.6
    body_indent = body_size * 2 if config.cjk else 14
    return {
        "cover_title": ParagraphStyle(
            "CoverTitle",
            fontName=fonts.bold,
            fontSize=25,
            leading=35,
            alignment=TA_CENTER,
            textColor=INK,
            wordWrap=wrap,
        ),
        "cover_subtitle": ParagraphStyle(
            "CoverSubtitle",
            fontName=fonts.body,
            fontSize=14,
            leading=22,
            alignment=TA_CENTER,
            textColor=ACCENT,
            wordWrap=wrap,
        ),
        "cover_meta": ParagraphStyle(
            "CoverMeta",
            fontName=fonts.light,
            fontSize=9.5,
            leading=15,
            alignment=TA_CENTER,
            textColor=MUTED,
            wordWrap=wrap,
        ),
        "body": ParagraphStyle(
            "Body",
            fontName=fonts.body,
            fontSize=body_size,
            leading=body_leading,
            alignment=TA_JUSTIFY,
            firstLineIndent=body_indent,
            spaceAfter=7,
            textColor=INK,
            wordWrap=wrap,
            allowWidows=0,
            allowOrphans=0,
        ),
        "front_body": ParagraphStyle(
            "FrontBody",
            fontName=fonts.body,
            fontSize=9.2,
            leading=14.2,
            alignment=TA_JUSTIFY,
            firstLineIndent=18.4 if config.cjk else 12,
            spaceAfter=5,
            textColor=INK,
            wordWrap=wrap,
            allowWidows=0,
            allowOrphans=0,
        ),
        "h1": ParagraphStyle(
            "Heading1",
            fontName=fonts.bold,
            fontSize=20,
            leading=28,
            alignment=TA_LEFT,
            spaceAfter=13,
            textColor=INK,
            keepWithNext=1,
            wordWrap=wrap,
        ),
        "h2": ParagraphStyle(
            "Heading2",
            fontName=fonts.bold,
            fontSize=14.2,
            leading=21,
            alignment=TA_LEFT,
            spaceBefore=15,
            spaceAfter=8,
            textColor=ACCENT,
            keepWithNext=1,
            wordWrap=wrap,
        ),
        "front_h2": ParagraphStyle(
            "FrontHeading2",
            fontName=fonts.bold,
            fontSize=13.2,
            leading=19,
            alignment=TA_LEFT,
            spaceBefore=10,
            spaceAfter=6,
            textColor=ACCENT,
            keepWithNext=1,
            wordWrap=wrap,
        ),
        "h3": ParagraphStyle(
            "Heading3",
            fontName=fonts.bold,
            fontSize=11.8,
            leading=17.5,
            alignment=TA_LEFT,
            spaceBefore=11,
            spaceAfter=5,
            textColor=INK,
            keepWithNext=1,
            wordWrap=wrap,
        ),
        "bullet": ParagraphStyle(
            "Bullet",
            fontName=fonts.body,
            fontSize=9.8,
            leading=15.2,
            alignment=TA_JUSTIFY,
            leftIndent=17,
            firstLineIndent=0,
            bulletIndent=3,
            spaceAfter=3.5,
            textColor=INK,
            wordWrap=wrap,
        ),
        "front_bullet": ParagraphStyle(
            "FrontBullet",
            fontName=fonts.body,
            fontSize=9.1,
            leading=13.7,
            alignment=TA_JUSTIFY,
            leftIndent=15,
            firstLineIndent=0,
            bulletIndent=2,
            spaceAfter=2.5,
            textColor=INK,
            wordWrap=wrap,
        ),
        "numbered": ParagraphStyle(
            "Numbered",
            fontName=fonts.body,
            fontSize=9.8,
            leading=15.2,
            alignment=TA_JUSTIFY,
            leftIndent=18,
            firstLineIndent=-15,
            spaceAfter=3.5,
            textColor=INK,
            wordWrap=wrap,
        ),
        "quote": ParagraphStyle(
            "Quote",
            fontName=fonts.body,
            fontSize=10,
            leading=16,
            alignment=TA_JUSTIFY,
            firstLineIndent=0,
            textColor=colors.HexColor("#454A50"),
            wordWrap=wrap,
        ),
        "front_quote": ParagraphStyle(
            "FrontQuote",
            fontName=fonts.body,
            fontSize=9.2,
            leading=14.2,
            alignment=TA_JUSTIFY,
            firstLineIndent=0,
            textColor=colors.HexColor("#454A50"),
            wordWrap=wrap,
        ),
        "table": ParagraphStyle(
            "TableCell",
            fontName=fonts.body,
            fontSize=7.25,
            leading=10.25,
            alignment=TA_LEFT,
            textColor=INK,
            wordWrap=wrap,
        ),
        "table_header": ParagraphStyle(
            "TableHeader",
            fontName=fonts.bold,
            fontSize=7.45,
            leading=10.5,
            alignment=TA_LEFT,
            textColor=INK,
            wordWrap=wrap,
        ),
        "toc": ParagraphStyle(
            "TOC",
            fontName=fonts.body,
            fontSize=9.1,
            leading=13.8,
            leftIndent=0,
            firstLineIndent=0,
            textColor=INK,
            wordWrap=wrap,
        ),
    }


def inline_markup(text: str, fonts: FontSet) -> str:
    """Translate the small, controlled Markdown inline subset used by the books."""

    tokens: list[str] = []

    def stash(value: str) -> str:
        key = f"@@MDTOKEN{len(tokens):05d}@@"
        tokens.append(value)
        return key

    def render(value: str) -> str:
        value = re.sub(
            r"<br\s*/?>", lambda _: stash("<br/>"), value, flags=re.IGNORECASE
        )
        value = re.sub(
            r"`([^`\n]+)`",
            lambda match: stash(
                f'<font name="{fonts.light}" color="#574A43">'
                f"{escape(match.group(1))}</font>"
            ),
            value,
        )
        value = re.sub(
            r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)",
            lambda match: stash(
                f"<link href={quoteattr(match.group(2))} color=\"#365F7A\">"
                f"{render(match.group(1))}</link>"
            ),
            value,
        )
        value = re.sub(
            r"\*\*([^*\n]+)\*\*",
            lambda match: stash(f"<b>{render(match.group(1))}</b>"),
            value,
        )
        value = re.sub(
            r"(?<!\*)\*([^*\n]+)\*(?!\*)",
            lambda match: stash(f"<i>{render(match.group(1))}</i>"),
            value,
        )
        rendered = escape(value)
        for index, token in enumerate(tokens):
            rendered = rendered.replace(f"@@MDTOKEN{index:05d}@@", token)
        return rendered

    return render(text)


def plain_heading(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[`*_]", "", text)
    return text.strip()


class BookDocTemplate(SimpleDocTemplate):
    """Document template with outline entries and a generated contents page."""

    def afterFlowable(self, flowable) -> None:
        level = getattr(flowable, "_outline_level", None)
        if level is None:
            return
        title = getattr(flowable, "_outline_title", "")
        key = getattr(flowable, "_bookmark_name", "")
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(title, key, level=level, closed=level < 2)
        if level == 0 and getattr(flowable, "_include_toc", True):
            self.notify("TOCEntry", (0, title, self.page, key))


def make_page_drawer(config: BookConfig, fonts: FontSet):
    def draw_page(canvas, doc) -> None:
        canvas.saveState()
        canvas.setTitle(config.title)
        canvas.setSubject(config.subject)
        canvas.setAuthor("Pybsama")
        canvas.setCreator("Pybsama with an AI-assisted editorial workflow")
        if doc.page > 1:
            width, height = A4
            canvas.setStrokeColor(RULE)
            canvas.setLineWidth(0.45)
            canvas.line(
                doc.leftMargin,
                height - 14 * mm,
                width - doc.rightMargin,
                height - 14 * mm,
            )
            canvas.setFont(fonts.light, 7.8)
            canvas.setFillColor(MUTED)
            canvas.drawString(
                doc.leftMargin, height - 11.2 * mm, config.running_head
            )
            canvas.drawRightString(
                width - doc.rightMargin, 10.5 * mm, str(doc.page)
            )
        canvas.restoreState()

    return draw_page


def is_block_start(line: str) -> bool:
    return bool(
        not line.strip()
        or re.match(r"^#{1,3}\s+", line)
        or line.strip() == "---"
        or line.startswith(">")
        or line.startswith("- ")
        or re.match(r"^\d+\.\s+", line)
        or line.startswith("|")
    )


def table_widths(column_count: int, available_width: float) -> list[float]:
    if column_count == 5:
        weights = [0.15, 0.13, 0.22, 0.25, 0.25]
    elif column_count == 4:
        weights = [0.19, 0.25, 0.27, 0.29]
    elif column_count == 3:
        weights = [0.25, 0.36, 0.39]
    elif column_count == 2:
        weights = [0.34, 0.66]
    else:
        weights = [1 / column_count] * column_count
    return [available_width * weight for weight in weights]


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(
        re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells
    )


def make_table(
    raw_lines: list[str],
    styles: dict[str, ParagraphStyle],
    fonts: FontSet,
    available_width: float,
):
    rows = [split_table_row(line) for line in raw_lines]
    rows = [row for row in rows if not is_separator_row(row)]
    column_count = max(len(row) for row in rows)
    for row in rows:
        row.extend([""] * (column_count - len(row)))

    rendered_rows = []
    for row_index, row in enumerate(rows):
        cell_style = styles["table_header"] if row_index == 0 else styles["table"]
        rendered_rows.append(
            [Paragraph(inline_markup(cell, fonts), cell_style) for cell in row]
        )

    table = LongTable(
        rendered_rows,
        colWidths=table_widths(column_count, available_width),
        repeatRows=1,
        splitByRow=1,
        hAlign="LEFT",
    )
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEADER),
        ("TEXTCOLOR", (0, 0), (-1, 0), INK),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, RULE),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.2),
        ("TOPPADDING", (0, 0), (-1, -1), 4.3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.3),
    ]
    for row_index in range(2, len(rendered_rows), 2):
        commands.append(("BACKGROUND", (0, row_index), (-1, row_index), TABLE_ALT))
    table.setStyle(TableStyle(commands))
    return table


def quote_box(
    lines: list[str],
    style: ParagraphStyle,
    fonts: FontSet,
    available_width: float,
):
    rendered_lines = [
        re.sub(r"<br/>\Z", "", inline_markup(line, fonts), count=1)
        for line in lines
    ]
    rendered_text = "<br/>".join(rendered_lines)
    box = Table(
        [[Paragraph(rendered_text, style)]],
        colWidths=[available_width],
        hAlign="LEFT",
    )
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PAPER_TINT),
                ("LINEBEFORE", (0, 0), (0, -1), 2.2, ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return box


def _add_outline_metadata(
    paragraph: Paragraph,
    level: int,
    title: str,
    counter: int,
    *,
    include_toc: bool = True,
) -> None:
    paragraph._outline_level = level
    paragraph._outline_title = plain_heading(title)
    paragraph._bookmark_name = f"heading-{counter:04d}"
    paragraph._include_toc = include_toc


def build_story(
    markdown: str,
    config: BookConfig,
    styles: dict[str, ParagraphStyle],
    fonts: FontSet,
    available_width: float,
) -> list:
    lines = markdown.splitlines()
    if not lines or not lines[0].startswith("# "):
        raise ValueError("Markdown must begin with an H1 title")
    try:
        first_rule = lines.index("---")
    except ValueError as exception:
        raise ValueError("Markdown front matter must end with a horizontal rule") from exception

    cover_title = lines[0].removeprefix("# ").strip()
    cover_subtitle = next(
        (
            line.removeprefix("## ").strip()
            for line in lines[1:first_rule]
            if line.startswith("## ")
        ),
        "",
    )
    cover_meta = next(
        (
            line.strip()
            for line in lines[1:first_rule]
            if line.strip().startswith(config.completed_prefix)
        ),
        "",
    )

    cover = Paragraph(inline_markup(cover_title, fonts), styles["cover_title"])
    _add_outline_metadata(cover, 0, cover_title, 1, include_toc=False)
    story: list = [
        Spacer(1, 61 * mm),
        cover,
        Spacer(1, 10 * mm),
        HRFlowable(
            width="34%",
            thickness=1,
            color=ACCENT,
            spaceBefore=0,
            spaceAfter=9 * mm,
            hAlign="CENTER",
        ),
        Paragraph(inline_markup(cover_subtitle, fonts), styles["cover_subtitle"]),
        Spacer(1, 36 * mm),
        Paragraph(inline_markup(cover_meta, fonts), styles["cover_meta"]),
        PageBreak(),
    ]

    index = first_rule + 1
    heading_counter = 1
    main_started = False
    skipping_manual_toc = False

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue

        heading_match = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading_match:
            hashes, title = heading_match.groups()
            level = len(hashes)
            title = title.strip()
            if level == 1:
                story.append(PageBreak())
                main_started = True
                heading_counter += 1
                paragraph = Paragraph(inline_markup(title, fonts), styles["h1"])
                _add_outline_metadata(paragraph, 0, title, heading_counter)
                story.append(paragraph)
                skipping_manual_toc = False
            elif level == 2:
                heading_counter += 1
                heading_style = styles["h2"] if main_started else styles["front_h2"]
                paragraph = Paragraph(inline_markup(title, fonts), heading_style)
                if main_started:
                    _add_outline_metadata(paragraph, 1, title, heading_counter)
                story.append(paragraph)
                if title == config.toc_heading:
                    contents = TableOfContents()
                    contents.levelStyles = [styles["toc"]]
                    contents.dotsMinLevel = 0
                    story.extend([Spacer(1, 2 * mm), contents, Spacer(1, 4 * mm)])
                    skipping_manual_toc = True
                else:
                    skipping_manual_toc = False
            else:
                heading_counter += 1
                paragraph = Paragraph(inline_markup(title, fonts), styles["h3"])
                if main_started:
                    _add_outline_metadata(paragraph, 2, title, heading_counter)
                story.append(paragraph)
                skipping_manual_toc = False
            index += 1
            continue

        if skipping_manual_toc and re.match(r"^\d+\.\s+", line):
            index += 1
            continue

        if stripped == "---":
            next_index = index + 1
            while next_index < len(lines) and not lines[next_index].strip():
                next_index += 1
            if next_index < len(lines) and lines[next_index].startswith("# "):
                index += 1
                continue
            story.append(
                HRFlowable(
                    width="100%",
                    thickness=0.55,
                    color=RULE,
                    spaceBefore=6,
                    spaceAfter=8,
                )
            )
            index += 1
            continue

        if line.startswith("|"):
            table_lines: list[str] = []
            while index < len(lines) and lines[index].startswith("|"):
                table_lines.append(lines[index])
                index += 1
            story.extend(
                [
                    Spacer(1, 2),
                    make_table(table_lines, styles, fonts, available_width),
                    Spacer(1, 8),
                ]
            )
            continue

        if line.startswith(">"):
            quote_lines: list[str] = []
            while index < len(lines) and lines[index].startswith(">"):
                quote_lines.append(lines[index].removeprefix(">").strip())
                index += 1
            story.extend(
                [
                    Spacer(1, 2),
                    quote_box(
                        quote_lines,
                        styles["quote"] if main_started else styles["front_quote"],
                        fonts,
                        available_width,
                    ),
                    Spacer(1, 8),
                ]
            )
            continue

        if line.startswith("- "):
            bullet_style = styles["bullet"] if main_started else styles["front_bullet"]
            while index < len(lines) and lines[index].startswith("- "):
                item = lines[index][2:].strip()
                story.append(
                    Paragraph(
                        inline_markup(item, fonts), bullet_style, bulletText="•"
                    )
                )
                index += 1
            story.append(Spacer(1, 3))
            continue

        numbered_match = re.match(r"^(\d+)\.\s+(.+)$", line)
        if numbered_match:
            while index < len(lines):
                current = re.match(r"^(\d+)\.\s+(.+)$", lines[index])
                if not current:
                    break
                number, item = current.groups()
                story.append(
                    Paragraph(
                        f"<b>{number}.</b> {inline_markup(item, fonts)}",
                        styles["numbered"],
                    )
                )
                index += 1
            story.append(Spacer(1, 3))
            continue

        paragraph_lines = [line.strip()]
        index += 1
        while index < len(lines) and not is_block_start(lines[index]):
            paragraph_lines.append(lines[index].strip())
            index += 1
        paragraph_text = " ".join(part for part in paragraph_lines if part)
        paragraph_style = styles["body"] if main_started else styles["front_body"]
        story.append(
            Paragraph(inline_markup(paragraph_text, fonts), paragraph_style)
        )

    return story


def build_pdf(
    input_path: Path, output_path: Path, config: BookConfig
) -> None:
    resolved_input = input_path.resolve()
    resolved_output = output_path.resolve()
    same_existing_file = (
        input_path.exists()
        and output_path.exists()
        and os.path.samefile(input_path, output_path)
    )
    if resolved_input == resolved_output or same_existing_file:
        raise ValueError(
            "PDF input and output must be different paths: "
            f"{resolved_input} and {resolved_output}"
        )

    fonts = register_fonts(config)
    styles = make_styles(config, fonts)
    markdown = input_path.read_text(encoding="utf-8")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{output_path.name}.",
        suffix=".tmp",
        dir=output_path.parent,
    )
    os.close(descriptor)
    temporary_output = Path(temporary_name)

    left_margin = 20 * mm
    right_margin = 20 * mm
    top_margin = 20 * mm
    bottom_margin = 18 * mm
    available_width = A4[0] - left_margin - right_margin

    try:
        doc = BookDocTemplate(
            str(temporary_output),
            pagesize=A4,
            leftMargin=left_margin,
            rightMargin=right_margin,
            topMargin=top_margin,
            bottomMargin=bottom_margin,
            title=config.title,
            author="Pybsama",
            subject=config.subject,
            creator="Pybsama with an AI-assisted editorial workflow",
            pageCompression=1,
            invariant=1,
        )
        story = build_story(markdown, config, styles, fonts, available_width)
        draw_page = make_page_drawer(config, fonts)
        doc.multiBuild(story, onFirstPage=draw_page, onLaterPages=draw_page)
        with temporary_output.open("rb") as handle:
            header = handle.read(5)
        if header != b"%PDF-":
            raise RuntimeError("PDF build did not produce a valid PDF header")
        try:
            reader = PdfReader(temporary_output, strict=True)
            if reader.is_encrypted:
                raise ValueError("generated PDF is encrypted")
            if len(reader.pages) == 0:
                raise ValueError("generated PDF has no pages")
            reader.pages[0].mediabox
        except Exception as exception:
            raise RuntimeError(
                "PDF build did not produce a valid PDF document"
            ) from exception
        temporary_output.chmod(0o644)
        os.replace(temporary_output, output_path)
    finally:
        if temporary_output.exists():
            temporary_output.unlink()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", required=True, choices=sorted(BOOKS))
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> int:
    arguments = parse_args()
    config = get_book_config(arguments.language)
    input_path = arguments.input or (
        PROJECT_ROOT / "editions" / arguments.language / "complete-analysis.md"
    )
    output_path = arguments.output or DEFAULT_OUTPUTS[arguments.language]
    build_pdf(input_path.resolve(), output_path.resolve(), config)
    print(output_path.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
