"""Check edition files against the manifest and heading crosswalk without mutating them."""

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit


HEADING_PATTERN = re.compile(r"^(#{1,3})\s+(.+)$")
HEADING_ID_PATTERN = re.compile(
    r"^(#{1,3})\s+(.+?)(?:\s+\{#([A-Za-z0-9][A-Za-z0-9_.:-]*)\})?\s*$"
)
MARKDOWN_LINK_PATTERN = re.compile(r"\[[^\]]*\]\(([^)\n]*)(\))?")
REQUIRED_CROSSWALK_COLUMNS = {"id", "module", "level", "zh-CN", "en", "de"}
CROSSWALK_COLUMNS = ["id", "module", "level", "zh-CN", "en", "de"]
DEFAULT_HAN_LIMITS = {"en": 200, "de": 200}

CANONICAL_MODULE_COUNTS = {
    "00-front-matter.md": (1, 4, 0),
    "01-introduction.md": (1, 9, 5),
    "02-prologue.md": (1, 16, 7),
    "03-part-one.md": (1, 17, 3),
    "04-part-two.md": (1, 20, 6),
    "05-part-three.md": (1, 20, 24),
    "06-part-four.md": (1, 24, 4),
    "07-conceptual-synthesis.md": (1, 17, 40),
    "08-form-intertext-pedagogy.md": (1, 15, 13),
    "09-ethics-politics-reception.md": (1, 18, 6),
    "10-conclusion.md": (1, 7, 0),
    "11-terms.md": (1, 1, 0),
    "12-dispute-matrix.md": (1, 1, 0),
    "13-chapter-index.md": (1, 7, 0),
    "14-key-passages.md": (1, 2, 0),
    "15-bibliography.md": (1, 4, 0),
}
CANONICAL_MODULES = list(CANONICAL_MODULE_COUNTS)
CORE_MODULES = CANONICAL_MODULES[:11]
CANONICAL_HEADING_COUNTS = {1: 16, 2: 182, 3: 108}
CANONICAL_CROSSWALK_ROWS = 306
CANONICAL_ARGUMENT_RECORDS = 167

ARGUMENT_FIELDS = [
    "Question",
    "Central claim",
    "Textual evidence and speaker",
    "Strong counter-reading",
    "Limitation",
    "German terms",
    "Shared sources",
]
ARGUMENT_HEADER_PATTERN = re.compile(
    r"^###\s+([A-Za-z0-9][A-Za-z0-9_.:-]*)\s+—\s+(.+?)\s*$"
)
SPEAKER_OR_SOURCE_PATTERN = re.compile(
    r"(查拉图斯特拉|叙述者|叙事者|讲述者|说话者|侏儒|动物|鹰|蛇|"
    r"走索者|丑角|圣者|群众|国王|魔术师|教皇|良心|最丑陋|影子|驴|"
    r"门徒|场景|尼采|皮平|帕克斯|考夫曼|海德格尔|雅斯贝尔斯|科利|"
    r"蒙蒂纳里|德里奥|斯泰格迈尔|莱特|弗兰科|霍卢布|安德森|威克斯|"
    r"Zarathustra|Nietzsche|narrator|speaker|scene|KSA|KGW|eKGWB|"
    r"Nietzsche Source|Project Gutenberg|Textlog|Cambridge|Oxford|De Gruyter|"
    r"Stanford Encyclopedia|SEP|DOI|BIB-\d{3}|Colli|Montinari|Pippin|Parkes|"
    r"Kaufmann|Heidegger|Jaspers|D['’]Iorio|Stegmaier|Leiter|Franco|Holub|"
    r"Lampert|Rosen|Higgins|Gooding-Williams|Jenkins|Zittel|Zavatta)",
    re.IGNORECASE,
)

GLOSSARY_COLUMNS = [
    "German source form",
    "Status",
    "Chinese rendering",
    "English rendering",
    "German analytical paraphrase",
    "Major contexts",
    "Common error",
    "Chosen trade-off",
]
GLOSSARY_STATUSES = {"source form", "analytical label", "cross-text label"}
REQUIRED_GLOSSARY_FORMS = [
    "Übermensch",
    "der letzte Mensch",
    "Selbstüberwindung",
    "Wille zur Macht",
    "Leib",
    "Mitleid",
    "Rache",
    "Ressentiment",
    "Wiederkunft",
    "Bejahung",
    "Untergang",
    "Übergang",
    "Geist der Schwere",
    "höhere Menschen",
    "Fernsten-Liebe",
    "schenkende Tugend",
]
MINIMUM_GLOSSARY_ROWS = 37

BIBLIOGRAPHY_FIELDS = [
    "Type",
    "Author",
    "Title",
    "Edition or date",
    "Citation",
    "Use note",
    "Links",
]
BIBLIOGRAPHY_TYPES = {
    "primary",
    "edition",
    "monograph",
    "article",
    "reference",
}
BIBLIOGRAPHY_HEADER_PATTERN = re.compile(
    r"^###\s+(BIB-\d{3})\s+—\s+(.+?)\s*$"
)
BIBLIOGRAPHY_ID_PATTERN = re.compile(r"^BIB-\d{3}$")

SOURCE_POLICY_SECTIONS = {
    1: (
        "public-domain text",
        "locator",
    ),
    2: (
        "project working translation",
        "critical edition",
    ),
    3: (
        "short quotation",
        "speaker",
        "locator",
    ),
    4: (
        "copyrighted modern source",
        "respective rights",
    ),
    5: (
        "CC BY-SA 4.0",
        "project original",
        "external",
    ),
    6: (
        "Pybsama",
        "modifications",
        "share-alike",
        "AI",
    ),
    7: (
        "linked, not relicensed",
        "availability",
        "terms",
    ),
}


def load_manifest(root: Path) -> dict:
    return json.loads((root / "shared" / "edition-manifest.json").read_text("utf-8"))


def extract_headings(markdown: str) -> list[tuple[int, str]]:
    return [
        (len(match.group(1)), match.group(2).strip())
        for line in markdown.splitlines()
        if (match := re.match(r"^(#{1,3})\s+(.+)$", line))
    ]


def count_han(markdown: str) -> int:
    return len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", markdown))


def relative_path(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def read_contract_text(root: Path, path: Path, label: str) -> tuple[Optional[str], list[str]]:
    """Read a required UTF-8, LF-terminated text file without hiding byte errors."""
    if not path.is_file():
        return None, [f"Missing {label}: {relative_path(root, path)}"]
    raw = path.read_bytes()
    errors: list[str] = []
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"{label} must not contain a UTF-8 byte-order mark")
    if b"\r" in raw:
        errors.append(f"{label} must use LF line endings")
    if raw and not raw.endswith(b"\n"):
        errors.append(f"{label} must end with a newline")
    try:
        return raw.decode("utf-8-sig"), errors
    except UnicodeDecodeError as exception:
        errors.append(f"{label} is not valid UTF-8: {exception}")
        return None, errors


def visible_heading(level: int, raw_title: str) -> tuple[int, str]:
    match = HEADING_ID_PATTERN.match("#" * level + " " + raw_title)
    if match:
        return level, match.group(2).strip()
    return level, raw_title.strip()


def canonical_crosswalk_rows(
    root: Path, manifest: dict
) -> tuple[list[dict[str, str]], list[str]]:
    rows: list[dict[str, str]] = []
    errors: list[str] = []
    level_counts: Counter[int] = Counter()
    module_counts: dict[str, Counter[int]] = {}
    chapters = root / "editions" / "zh-CN" / "chapters"

    for module in manifest.get("modules", []):
        path = chapters / module
        if not path.is_file():
            errors.append(
                f"Missing frozen Chinese module for crosswalk: {relative_path(root, path)}"
            )
            continue
        headings = extract_headings(path.read_text(encoding="utf-8"))
        counts: Counter[int] = Counter(level for level, _ in headings)
        module_counts[module] = counts
        level_counts.update(counts)
        slug = Path(module).stem
        for position, (level, title) in enumerate(headings, start=1):
            rows.append(
                {
                    "id": f"{slug}-H{level}-{position:03d}",
                    "module": module,
                    "level": str(level),
                    "zh-CN": title,
                    "en": "",
                    "de": "",
                }
            )

    if manifest.get("modules") == CANONICAL_MODULES:
        if len(rows) != CANONICAL_CROSSWALK_ROWS:
            errors.append(
                "Frozen Chinese heading inventory mismatch: "
                f"expected {CANONICAL_CROSSWALK_ROWS}, found {len(rows)}"
            )
        actual_levels = {level: level_counts[level] for level in (1, 2, 3)}
        if actual_levels != CANONICAL_HEADING_COUNTS:
            errors.append(
                "Frozen Chinese heading levels mismatch: "
                f"expected {CANONICAL_HEADING_COUNTS}, found {actual_levels}"
            )
        for module, expected_tuple in CANONICAL_MODULE_COUNTS.items():
            counts = module_counts.get(module, Counter())
            actual_tuple = tuple(counts[level] for level in (1, 2, 3))
            if actual_tuple != expected_tuple:
                errors.append(
                    f"Frozen Chinese heading counts mismatch for {module}: "
                    f"expected {expected_tuple}, found {actual_tuple}"
                )
    return rows, errors


def parse_crosswalk(
    root: Path,
) -> tuple[list[dict[str, str]], list[str]]:
    path = root / "shared" / "heading-crosswalk.csv"
    markdown, errors = read_contract_text(root, path, "heading crosswalk")
    if markdown is None:
        return [], errors

    reader = csv.DictReader(markdown.splitlines())
    if reader.fieldnames != CROSSWALK_COLUMNS:
        errors.append(
            "Heading crosswalk header mismatch: expected "
            + ",".join(CROSSWALK_COLUMNS)
        )
        return [], errors

    rows: list[dict[str, str]] = []
    for line_number, raw_row in enumerate(reader, start=2):
        if None in raw_row:
            errors.append(
                f"Heading crosswalk has extra columns at line {line_number}"
            )
            continue
        row = {column: (raw_row.get(column) or "").strip() for column in CROSSWALK_COLUMNS}
        if not any(row.values()):
            errors.append(f"Heading crosswalk has a blank row at line {line_number}")
            continue
        rows.append(row)
    return rows, errors


def validate_crosswalk(
    root: Path, manifest: dict
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[str]]:
    canonical_rows, errors = canonical_crosswalk_rows(root, manifest)
    rows, parse_errors = parse_crosswalk(root)
    errors.extend(parse_errors)
    if not rows:
        return rows, canonical_rows, errors

    seen_ids: set[str] = set()
    modules = set(manifest.get("modules", []))
    for line_number, row in enumerate(rows, start=2):
        identifier = row["id"]
        if not identifier:
            errors.append(f"Heading crosswalk has an empty ID at line {line_number}")
        elif identifier in seen_ids:
            errors.append(
                f"Duplicate heading ID '{identifier}' in heading crosswalk at line {line_number}"
            )
        seen_ids.add(identifier)
        if row["module"] not in modules:
            errors.append(
                f"Heading crosswalk has unknown module '{row['module']}' at line {line_number}"
            )
        if row["level"] not in {"1", "2", "3"}:
            errors.append(
                f"Heading crosswalk has invalid level '{row['level']}' at line {line_number}"
            )
        if not row["zh-CN"]:
            errors.append(
                f"Heading crosswalk has a blank zh-CN title at line {line_number}"
            )

    if len(rows) != len(canonical_rows):
        errors.append(
            "Heading crosswalk row count mismatch: "
            f"expected {len(canonical_rows)}, found {len(rows)}"
        )

    for position, (actual, expected) in enumerate(
        zip(rows, canonical_rows), start=1
    ):
        for column in ("id", "module", "level", "zh-CN"):
            if actual[column] != expected[column]:
                errors.append(
                    f"Heading crosswalk mismatch at row {position}, column {column}: "
                    f"expected '{expected[column]}', found '{actual[column]}'"
                )
                break

    if len(rows) > len(canonical_rows):
        for row in rows[len(canonical_rows) : len(canonical_rows) + 3]:
            errors.append(f"Unexpected heading crosswalk row: {row['id'] or '<empty>'}")
    elif len(canonical_rows) > len(rows):
        for row in canonical_rows[len(rows) : len(rows) + 3]:
            errors.append(f"Missing heading crosswalk row: {row['id']}")

    # Translation titles are either wholly absent for an unwritten module or
    # exactly equal to the visible headings of the corresponding module.
    rows_by_module: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        rows_by_module[row["module"]].append(row)
    for language in ("en", "de"):
        for module in manifest.get("modules", []):
            target_path = root / "editions" / language / "chapters" / module
            target_rows = rows_by_module.get(module, [])
            if not target_path.is_file():
                populated = [row["id"] for row in target_rows if row[language]]
                if populated:
                    errors.append(
                        f"Heading crosswalk has {language} titles for missing module {module}"
                    )
                continue
            target_headings = [
                visible_heading(level, title)
                for level, title in extract_headings(
                    target_path.read_text(encoding="utf-8")
                )
            ]
            target_values = [
                (int(row["level"]), row[language])
                for row in target_rows
                if row["level"] in {"1", "2", "3"}
            ]
            if target_values != target_headings:
                errors.append(
                    f"Heading crosswalk {language} sequence mismatch for {module}"
                )
    return rows, canonical_rows, errors


def parse_fixed_records(
    markdown: str,
    header_pattern: re.Pattern[str],
    required_fields: list[str],
    record_name: str,
) -> tuple[list[dict[str, object]], list[str]]:
    records: list[dict[str, object]] = []
    errors: list[str] = []
    current: Optional[dict[str, object]] = None

    def finish_record() -> None:
        nonlocal current
        if current is None:
            return
        fields = current["fields"]
        assert isinstance(fields, dict)
        for field in required_fields:
            values = fields.get(field, [])
            if len(values) == 0:
                errors.append(
                    f"{record_name} {current['id']} is missing field '{field}'"
                )
            elif len(values) > 1:
                errors.append(
                    f"{record_name} {current['id']} repeats field '{field}'"
                )
        records.append(current)
        current = None

    field_pattern = re.compile(r"^-\s+([^:]+):\s*(.*)$")
    for line_number, line in enumerate(markdown.splitlines(), start=1):
        if line.startswith("### "):
            finish_record()
            match = header_pattern.match(line)
            if not match:
                errors.append(
                    f"Malformed {record_name.lower()} header at line {line_number}: {line}"
                )
                current = None
                continue
            current = {
                "id": match.group(1),
                "title": match.group(2).strip(),
                "line": line_number,
                "fields": defaultdict(list),
            }
            continue
        if current is None or not line.startswith("- "):
            continue
        match = field_pattern.match(line)
        if not match:
            errors.append(
                f"Malformed field in {record_name} {current['id']} at line {line_number}"
            )
            continue
        field = match.group(1).strip()
        value = match.group(2).strip()
        if field not in required_fields:
            errors.append(
                f"Unexpected field '{field}' in {record_name} {current['id']}"
            )
            continue
        fields = current["fields"]
        assert isinstance(fields, dict)
        fields[field].append(value)
    finish_record()
    return records, errors


def record_value(record: dict[str, object], field: str) -> str:
    fields = record["fields"]
    assert isinstance(fields, dict)
    values = fields.get(field, [])
    return values[0].strip() if len(values) == 1 else ""


def split_markdown_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped[:-1]
    cells: list[str] = []
    buffer: list[str] = []
    escaped = False
    for character in stripped:
        if escaped:
            if character == "|":
                buffer.append("|")
            else:
                buffer.extend(("\\", character))
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == "|":
            cells.append("".join(buffer).strip())
            buffer = []
        else:
            buffer.append(character)
    if escaped:
        buffer.append("\\")
    cells.append("".join(buffer).strip())
    return cells


def parse_glossary_table(
    root: Path,
) -> tuple[list[dict[str, str]], list[str]]:
    path = root / "shared" / "trilingual-glossary.md"
    markdown, errors = read_contract_text(root, path, "trilingual glossary")
    if markdown is None:
        return [], errors
    lines = markdown.splitlines()
    header_index: Optional[int] = None
    for index, line in enumerate(lines):
        if "|" in line and split_markdown_table_row(line) == GLOSSARY_COLUMNS:
            header_index = index
            break
    if header_index is None:
        errors.append(
            "Trilingual glossary is missing the exact eight-column table header"
        )
        return [], errors
    if header_index + 1 >= len(lines):
        errors.append("Trilingual glossary is missing its table separator")
        return [], errors
    separator = split_markdown_table_row(lines[header_index + 1])
    if len(separator) != len(GLOSSARY_COLUMNS) or not all(
        re.fullmatch(r":?-{3,}:?", cell) for cell in separator
    ):
        errors.append("Trilingual glossary has an invalid table separator")
        return [], errors

    rows: list[dict[str, str]] = []
    for line_number, line in enumerate(lines[header_index + 2 :], start=header_index + 3):
        if not line.strip():
            if rows:
                break
            continue
        if "|" not in line:
            if rows:
                break
            continue
        cells = split_markdown_table_row(line)
        if len(cells) != len(GLOSSARY_COLUMNS):
            errors.append(
                f"Trilingual glossary row {line_number} has {len(cells)} cells; expected 8"
            )
            continue
        rows.append(dict(zip(GLOSSARY_COLUMNS, cells)))
    return rows, errors


def normalize_term(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value)
    normalized = normalized.replace("’", "'").replace("`", "")
    normalized = re.sub(r"[*_]", "", normalized)
    normalized = re.sub(r"^(?:der|die|das)\s+", "", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"[\-\u00ad\u2010\u2011\u2012\u2013\u2212]", "", normalized)
    normalized = re.sub(r"[\s.·:;,/(){}\[\]\"']", "", normalized)
    return normalized.casefold()


def glossary_source_variants(source_form: str) -> set[str]:
    candidates = [source_form]
    candidates.extend(re.findall(r"`([^`]+)`", source_form))
    candidates.extend(re.findall(r"\(([^)]+)\)", source_form))
    candidates.extend(re.split(r"[;/,]", source_form))
    variants: set[str] = set()
    for candidate in candidates:
        candidate = re.sub(
            r"^(?:alias(?:es)?|also|auch|cross-text|analytical)\s*:?\s*",
            "",
            candidate.strip(),
            flags=re.IGNORECASE,
        )
        normalized = normalize_term(candidate)
        if normalized:
            variants.add(normalized)
    return variants


def validate_glossary(
    root: Path,
) -> tuple[set[str], list[str]]:
    rows, errors = parse_glossary_table(root)
    if len(rows) < MINIMUM_GLOSSARY_ROWS:
        errors.append(
            f"Trilingual glossary has {len(rows)} rows; expected at least {MINIMUM_GLOSSARY_ROWS}"
        )
    variants: set[str] = set()
    seen_primary: set[str] = set()
    for row_number, row in enumerate(rows, start=1):
        for column in GLOSSARY_COLUMNS:
            if not row[column].strip():
                errors.append(
                    f"Trilingual glossary row {row_number} has an empty '{column}' cell"
                )
        if row["Status"] not in GLOSSARY_STATUSES:
            errors.append(
                f"Trilingual glossary row {row_number} has invalid Status '{row['Status']}'"
            )
        source_variants = glossary_source_variants(row["German source form"])
        primary = normalize_term(row["German source form"])
        if primary and primary in seen_primary:
            errors.append(
                f"Duplicate normalized glossary source form in row {row_number}: "
                f"{row['German source form']}"
            )
        seen_primary.add(primary)
        variants.update(source_variants)
    for required in REQUIRED_GLOSSARY_FORMS:
        if normalize_term(required) not in variants:
            errors.append(f"Trilingual glossary is missing required form '{required}'")
    return variants, errors


def normalize_bibliography_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"[`*_]", "", normalized)
    normalized = re.sub(r"https?://\S+", "", normalized)
    normalized = re.sub(r"[^\w]+", " ", normalized, flags=re.UNICODE)
    return " ".join(normalized.split())


def valid_http_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.netloc)
        and not any(character.isspace() for character in url)
    )


def bibliography_urls_outside_links(markdown: str) -> list[str]:
    """Report URL placement errors without judging destination authority."""
    errors: list[str] = []
    inside_record = False
    for line_number, line in enumerate(markdown.splitlines(), start=1):
        if line.startswith("### "):
            inside_record = bool(BIBLIOGRAPHY_HEADER_PATTERN.match(line))
        is_links_field = inside_record and line.startswith("- Links:")
        if is_links_field or not re.search(r"https?://", line):
            continue
        destinations = re.findall(r"https?://[^\s<]+", line)
        rendered = ", ".join(destination.rstrip(".,;:)]}") for destination in destinations)
        errors.append(
            "HTTP(S) URL outside a recognized bibliography Links field "
            f"at line {line_number}: {rendered}"
        )
    return errors


def validate_bibliography(
    root: Path,
) -> tuple[set[str], list[str]]:
    """Validate record structure and URL syntax/placement.

    Whether a destination is the canonical record for a cited work, and whether
    the prose identity is bibliographically complete, remain manual audit gates.
    """
    path = root / "shared" / "bibliography.md"
    markdown, errors = read_contract_text(root, path, "shared bibliography")
    if markdown is None:
        return set(), errors
    errors.extend(bibliography_urls_outside_links(markdown))
    records, record_errors = parse_fixed_records(
        markdown,
        BIBLIOGRAPHY_HEADER_PATTERN,
        BIBLIOGRAPHY_FIELDS,
        "Bibliography record",
    )
    errors.extend(record_errors)
    identifiers: set[str] = set()
    normalized_keys: dict[tuple[str, str, str], str] = {}
    for position, record in enumerate(records, start=1):
        identifier = str(record["id"])
        expected_identifier = f"BIB-{position:03d}"
        if identifier != expected_identifier:
            errors.append(
                f"Bibliography IDs must be consecutive: expected {expected_identifier}, "
                f"found {identifier}"
            )
        if not BIBLIOGRAPHY_ID_PATTERN.fullmatch(identifier):
            errors.append(f"Malformed bibliography ID '{identifier}'")
        if identifier in identifiers:
            errors.append(f"Duplicate bibliography ID '{identifier}'")
        identifiers.add(identifier)
        for field in BIBLIOGRAPHY_FIELDS:
            value = record_value(record, field)
            if not value:
                errors.append(
                    f"Bibliography record {identifier} has an empty field '{field}'"
                )
        entry_type = record_value(record, "Type")
        if entry_type not in BIBLIOGRAPHY_TYPES:
            errors.append(
                f"Bibliography record {identifier} has invalid Type '{entry_type}'"
            )
        key = (
            normalize_bibliography_key(record_value(record, "Author")),
            normalize_bibliography_key(record_value(record, "Title")),
            normalize_bibliography_key(record_value(record, "Edition or date")),
        )
        if all(key):
            if key in normalized_keys:
                errors.append(
                    f"Duplicate normalized bibliography key in {identifier} and "
                    f"{normalized_keys[key]}"
                )
            else:
                normalized_keys[key] = identifier
        links_value = record_value(record, "Links")
        matches = list(MARKDOWN_LINK_PATTERN.finditer(links_value))
        valid_destinations: list[str] = []
        for match in matches:
            destination = match.group(1).strip()
            if not match.group(2) or not valid_http_url(destination):
                errors.append(
                    f"Bibliography record {identifier} has malformed direct URL "
                    f"'{destination}'"
                )
            else:
                valid_destinations.append(destination)
        if not valid_destinations:
            errors.append(
                f"Bibliography record {identifier} has no direct HTTP(S) Markdown link"
            )
        residual = MARKDOWN_LINK_PATTERN.sub("", links_value)
        residual = re.sub(r"[\s;,]+", "", residual)
        if residual:
            errors.append(
                f"Bibliography record {identifier} has unexplained Links content: {residual}"
            )
    if not records:
        errors.append("Shared bibliography contains no BIB records")
    return identifiers, errors


def core_h2_rows(
    canonical_rows: list[dict[str, str]], manifest: dict
) -> list[dict[str, str]]:
    manifest_modules = manifest.get("modules", [])
    if manifest_modules == CANONICAL_MODULES:
        core_modules = set(CORE_MODULES)
    else:
        known_core = [module for module in manifest_modules if module in CORE_MODULES]
        core_modules = set(known_core or manifest_modules)
    return [
        row
        for row in canonical_rows
        if row["module"] in core_modules and row["level"] == "2"
    ]


def parse_delimited_values(value: str) -> list[str]:
    return [
        re.sub(r"^[`*_]+|[`*_]+$", "", item.strip())
        for item in re.split(r"[;,]", value)
        if item.strip()
    ]


def validate_argument_map(
    root: Path,
    manifest: dict,
    canonical_rows: list[dict[str, str]],
    glossary_terms: set[str],
    bibliography_ids: set[str],
) -> list[str]:
    path = root / "shared" / "argument-map.md"
    markdown, errors = read_contract_text(root, path, "argument map")
    if markdown is None:
        return errors
    records, record_errors = parse_fixed_records(
        markdown,
        ARGUMENT_HEADER_PATTERN,
        ARGUMENT_FIELDS,
        "Argument record",
    )
    errors.extend(record_errors)

    expected_rows = core_h2_rows(canonical_rows, manifest)
    if (
        manifest.get("modules") == CANONICAL_MODULES
        and len(expected_rows) != CANONICAL_ARGUMENT_RECORDS
    ):
        errors.append(
            "Core H2 inventory mismatch: "
            f"expected {CANONICAL_ARGUMENT_RECORDS}, found {len(expected_rows)}"
        )
    expected_ids = [row["id"] for row in expected_rows]
    expected_titles = {row["id"]: row["zh-CN"] for row in expected_rows}
    actual_ids = [str(record["id"]) for record in records]
    if len(records) != len(expected_rows):
        errors.append(
            f"Argument record count mismatch: expected {len(expected_rows)}, found {len(records)}"
        )
    duplicate_ids = [
        identifier
        for identifier, count in Counter(actual_ids).items()
        if count > 1
    ]
    for identifier in duplicate_ids:
        errors.append(f"Duplicate argument record ID '{identifier}'")
    missing_ids = [identifier for identifier in expected_ids if identifier not in set(actual_ids)]
    extra_ids = [identifier for identifier in actual_ids if identifier not in set(expected_ids)]
    for identifier in missing_ids[:5]:
        errors.append(f"Missing argument record '{identifier}'")
    for identifier in extra_ids[:5]:
        errors.append(f"Unexpected argument record '{identifier}'")
    if not missing_ids and not extra_ids and actual_ids != expected_ids:
        errors.append("Argument records are not in canonical crosswalk order")

    placeholder_pattern = re.compile(
        r"^(?:todo|tbd|n/?a|<[^>]+>|\[?placeholder\]?)$", re.IGNORECASE
    )
    for record in records:
        identifier = str(record["id"])
        if identifier in expected_titles and record["title"] != expected_titles[identifier]:
            errors.append(
                f"Argument record {identifier} title mismatch: expected "
                f"'{expected_titles[identifier]}', found '{record['title']}'"
            )
        for field in ARGUMENT_FIELDS:
            value = record_value(record, field)
            if not value:
                errors.append(
                    f"Argument record {identifier} has an empty field '{field}'"
                )
            elif field not in {"German terms"} and placeholder_pattern.fullmatch(value):
                errors.append(
                    f"Argument record {identifier} has placeholder content in '{field}'"
                )
        evidence = record_value(record, "Textual evidence and speaker")
        if evidence and not SPEAKER_OR_SOURCE_PATTERN.search(evidence):
            errors.append(
                f"Argument record {identifier} evidence does not identify a "
                "speaker, scene, or scholarly/edition source"
            )

        term_value = record_value(record, "German terms")
        term_items = parse_delimited_values(term_value)
        if not term_items:
            errors.append(f"Argument record {identifier} has no German terms value")
        elif len(term_items) == 1 and term_items[0].casefold() == "none":
            pass
        else:
            if any(item.casefold() == "none" for item in term_items):
                errors.append(
                    f"Argument record {identifier} mixes 'None' with glossary terms"
                )
            for term in term_items:
                if normalize_term(term) not in glossary_terms:
                    errors.append(
                        f"Argument record {identifier} has unresolved German term '{term}'"
                    )

        source_value = record_value(record, "Shared sources")
        source_items = parse_delimited_values(source_value)
        if not source_items:
            errors.append(f"Argument record {identifier} has no Shared sources IDs")
        for source_id in source_items:
            if not BIBLIOGRAPHY_ID_PATTERN.fullmatch(source_id):
                errors.append(
                    f"Argument record {identifier} has malformed source ID '{source_id}'"
                )
            elif source_id not in bibliography_ids:
                errors.append(
                    f"Argument record {identifier} has unresolved source ID '{source_id}'"
                )
    return errors


def normalize_policy_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    normalized = normalized.replace("’", "'")
    normalized = re.sub(r"'s\b", "", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"[\u2010\u2011\u2012\u2013\u2212]", "-", normalized)
    return " ".join(normalized.casefold().split())


def validate_source_policy(root: Path) -> list[str]:
    path = root / "shared" / "source-policy.md"
    markdown, errors = read_contract_text(root, path, "source policy")
    if markdown is None:
        return errors
    heading_pattern = re.compile(r"^##\s+([1-7])\.\s+(.+?)\s*$")
    sections: list[tuple[int, str]] = []
    current_number: Optional[int] = None
    current_lines: list[str] = []
    for line in markdown.splitlines():
        match = heading_pattern.match(line)
        if match:
            if current_number is not None:
                sections.append((current_number, "\n".join(current_lines)))
            current_number = int(match.group(1))
            current_lines = [match.group(2)]
        elif current_number is not None:
            current_lines.append(line)
    if current_number is not None:
        sections.append((current_number, "\n".join(current_lines)))

    numbers = [number for number, _ in sections]
    if numbers != list(range(1, 8)):
        errors.append(
            "Source policy must contain exactly seven ordered numbered H2 sections "
            f"(found {numbers})"
        )
    by_number = {number: body for number, body in sections}
    for number, phrases in SOURCE_POLICY_SECTIONS.items():
        normalized_body = normalize_policy_text(by_number.get(number, ""))
        for phrase in phrases:
            if normalize_policy_text(phrase) not in normalized_body:
                errors.append(
                    f"Source policy section {number} is missing boundary phrase '{phrase}'"
                )
        if number == 6 and not re.search(r"\blicen[cs]e\b", normalized_body):
            errors.append(
                "Source policy section 6 must require a licence/license link"
            )
    return errors


def validate_aggregate_match(root: Path, language: str, manifest: dict) -> list[str]:
    chapter_dir = root / "editions" / language / "chapters"
    paths = [chapter_dir / module for module in manifest.get("modules", [])]
    if any(not path.is_file() for path in paths):
        return []
    aggregate = root / "editions" / language / manifest["aggregate"]
    if not aggregate.is_file():
        return []
    expected = "\n\n---\n\n".join(
        path.read_text(encoding="utf-8").rstrip() for path in paths
    ) + "\n"
    actual = aggregate.read_text(encoding="utf-8")
    if actual != expected:
        return [
            f"Aggregate mismatch for {relative_path(root, aggregate)}: "
            "content is not the deterministic module assembly"
        ]
    return []


def validate_shared_layer(root: Path) -> list[str]:
    """Validate shared-layer structural contracts exactly once.

    Semantic source identity and destination authority remain separate manual
    review gates.
    """
    errors: list[str] = []
    try:
        manifest = load_manifest(root)
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exception:
        return [f"Cannot load edition manifest: {exception}"]

    _crosswalk_rows, canonical_rows, crosswalk_errors = validate_crosswalk(
        root, manifest
    )
    errors.extend(crosswalk_errors)
    glossary_terms, glossary_errors = validate_glossary(root)
    errors.extend(glossary_errors)
    bibliography_ids, bibliography_errors = validate_bibliography(root)
    errors.extend(bibliography_errors)
    errors.extend(
        validate_argument_map(
            root,
            manifest,
            canonical_rows,
            glossary_terms,
            bibliography_ids,
        )
    )
    errors.extend(validate_source_policy(root))
    if "zh-CN" in manifest.get("languages", []):
        errors.extend(validate_aggregate_match(root, "zh-CN", manifest))
    return errors


def load_crosswalk(root: Path, language: str) -> tuple[dict[str, list[dict[str, str]]], list[str]]:
    crosswalk_path = root / "shared" / "heading-crosswalk.csv"
    if not crosswalk_path.is_file():
        return {}, [f"Missing heading crosswalk: {relative_path(root, crosswalk_path)}"]

    with crosswalk_path.open(encoding="utf-8", newline="") as file_handle:
        reader = csv.DictReader(file_handle)
        fieldnames = set(reader.fieldnames or [])
        missing_columns = REQUIRED_CROSSWALK_COLUMNS - fieldnames
        if missing_columns:
            return {}, [
                "Heading crosswalk is missing columns: "
                + ", ".join(sorted(missing_columns))
            ]
        rows = list(reader)

    expected_by_module: dict[str, list[dict[str, str]]] = defaultdict(list)
    errors: list[str] = []
    seen_ids: set[str] = set()
    for line_number, row in enumerate(rows, start=2):
        identifier = (row.get("id") or "").strip()
        if not identifier:
            errors.append(f"Heading crosswalk has an empty ID at line {line_number}")
            continue
        if identifier in seen_ids:
            errors.append(f"Duplicate heading ID '{identifier}' in heading crosswalk at line {line_number}")
        seen_ids.add(identifier)
        title = (row.get(language) or "").strip()
        if title:
            expected_by_module[(row.get("module") or "").strip()].append(
                {
                    "id": identifier,
                    "level": (row.get("level") or "").strip(),
                    "title": title,
                }
            )
    return expected_by_module, errors


def malformed_links(markdown: str, display_path: str) -> list[str]:
    errors: list[str] = []
    for line_number, line in enumerate(markdown.splitlines(), start=1):
        for match in MARKDOWN_LINK_PATTERN.finditer(line):
            url = match.group(1).strip()
            if not url.startswith(("http:", "https:")):
                continue
            try:
                parsed = urlsplit(url)
            except ValueError:
                parsed = None
            if (
                not match.group(2)
                or parsed is None
                or parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or any(character.isspace() for character in url)
            ):
                errors.append(
                    f"Malformed HTTP(S) Markdown link in {display_path}:{line_number}: {url}"
                )
    return errors


def validate_module(
    path: Path,
    display_path: str,
    expected_headings: list[dict[str, str]],
    han_limit: Optional[int],
    seen_ids: set[str],
) -> list[str]:
    markdown = path.read_text(encoding="utf-8")
    headings = extract_headings(markdown)
    errors: list[str] = []

    if not headings:
        errors.append(f"Missing heading in {display_path}")
    if len(headings) != len(expected_headings):
        errors.append(
            f"Heading count mismatch for {display_path}: expected {len(expected_headings)}, found {len(headings)}"
        )

    for index, (level, raw_title) in enumerate(headings):
        match = HEADING_ID_PATTERN.match("#" * level + " " + raw_title)
        title = raw_title
        identifier = None
        if match:
            title = match.group(2).strip()
            identifier = match.group(3)
        if identifier:
            if identifier in seen_ids:
                line_number = next(
                    number
                    for number, line in enumerate(markdown.splitlines(), start=1)
                    if line == "#" * level + " " + raw_title
                )
                errors.append(
                    f"Duplicate heading ID '{identifier}' in {display_path}:{line_number}"
                )
            seen_ids.add(identifier)
        if index < len(expected_headings):
            expected = expected_headings[index]
            if str(level) != expected["level"] or title != expected["title"]:
                errors.append(
                    f"Heading mismatch for {display_path} at position {index + 1}: "
                    f"expected H{expected['level']} '{expected['title']}', "
                    f"found H{level} '{title}'"
                )

    if han_limit is not None:
        han_count = count_han(markdown)
        if han_count > han_limit:
            errors.append(
                f"Untranslated Han text in {display_path}: {han_count} characters (limit {han_limit})"
            )
    errors.extend(malformed_links(markdown, display_path))
    return errors


def validate_language(
    root: Path,
    language: str,
    allow_partial: bool = False,
    check_aggregate_content: bool = True,
    include_shared_crosswalk_errors: bool = True,
) -> list[str]:
    """Return stable reader-facing structural errors for one edition."""
    manifest = load_manifest(root)
    if language not in manifest["languages"]:
        return [f"Unsupported language: {language}"]

    expected_by_module, crosswalk_errors = load_crosswalk(root, language)
    errors = crosswalk_errors if include_shared_crosswalk_errors else []
    configured_limits = manifest.get("validation", {}).get("max_han_characters", {})
    han_limit = configured_limits.get(language, DEFAULT_HAN_LIMITS.get(language))
    chapters = root / "editions" / language / "chapters"
    seen_ids: set[str] = set()

    for module in manifest["modules"]:
        module_path = chapters / module
        display_path = relative_path(root, module_path)
        if not module_path.is_file():
            if not allow_partial:
                errors.append(f"Missing module: {display_path}")
            continue
        errors.extend(
            validate_module(
                module_path,
                display_path,
                expected_by_module.get(module, []),
                han_limit,
                seen_ids,
            )
        )

    aggregate_path = root / "editions" / language / manifest["aggregate"]
    if not allow_partial and not aggregate_path.is_file():
        errors.append(f"Missing aggregate: {relative_path(root, aggregate_path)}")
    elif not allow_partial and check_aggregate_content:
        errors.extend(validate_aggregate_match(root, language, manifest))
    return errors


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate edition structure without changing repository files."
    )
    parser.add_argument(
        "--root", type=Path, default=Path.cwd(), help="repository root (default: cwd)"
    )
    parser.add_argument(
        "--language",
        action="append",
        help="language to validate; may be supplied more than once",
    )
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="allow absent future modules and skip aggregate validation",
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    root = arguments.root.resolve()
    manifest = load_manifest(root)
    languages = arguments.language or manifest["languages"]
    errors = [f"shared: {error}" for error in validate_shared_layer(root)]
    for language in languages:
        language_errors = validate_language(
            root,
            language,
            arguments.allow_partial,
            check_aggregate_content=language != "zh-CN",
            include_shared_crosswalk_errors=False,
        )
        errors.extend(f"{language}: {error}" for error in language_errors)
    if errors:
        print("\n".join(errors))
        return 1
    print("Edition validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
