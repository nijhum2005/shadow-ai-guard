
import io
import os
import zipfile
from email import policy
from email.parser import BytesParser

from pypdf import PdfReader
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from odf.opendocument import load as load_ods
from odf import teletype
from odf.table import Table, TableRow, TableCell, CoveredTableCell
from odf.text import P


MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_EXTRACTED_CHARS = 2_000_000
MAX_ARCHIVE_FILES = 20
MAX_ARCHIVE_UNPACKED = 5_000_000

TEXT_EXTENSIONS = {
    ".txt", ".csv", ".tsv", ".md", ".log",
    ".json", ".xml", ".yaml", ".yml",
    ".py", ".js", ".ts", ".java", ".sql",
    ".html", ".sh", ".ps1", ".toml",
    ".env", ".ini", ".cfg", ".conf"
}

SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {
    ".pdf", ".docx", ".xlsx", ".pptx", ".ods", ".eml", ".zip"
}


def check_size(data):
    if not data:
        raise ValueError("Empty file")

    if len(data) > MAX_FILE_BYTES:
        raise ValueError("File exceeds the 25 MB limit")


def check_text(text):
    if not text or not text.strip():
        raise ValueError("No extractable text found")

    if len(text) > MAX_EXTRACTED_CHARS:
        raise ValueError("Extracted content exceeds the limit")

    return text


def extract_text_file(data):
    return data.decode("utf-8-sig", errors="strict")


def extract_pdf(data):
    if not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF signature")

    reader = PdfReader(io.BytesIO(data), strict=True)

    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported")

    if len(reader.pages) > 200:
        raise ValueError("PDF has too many pages")

    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_docx(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ValueError("Invalid DOCX structure")

    document = Document(io.BytesIO(data))
    parts = [paragraph.text for paragraph in document.paragraphs]

    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))

    return "\n".join(parts)


def extract_xlsx(data):
    workbook = load_workbook(
        io.BytesIO(data),
        read_only=True,
        data_only=False
    )

    parts = []

    try:
        for sheet in workbook.worksheets:
            parts.append(f"Sheet: {sheet.title}")

            for row in sheet.iter_rows(values_only=True):
                values = [str(value) for value in row if value is not None]
                if values:
                    parts.append(" | ".join(values))
    finally:
        workbook.close()

    return "\n".join(parts)


def extract_pptx(data):
    presentation = Presentation(io.BytesIO(data))
    parts = []

    if len(presentation.slides) > 200:
        raise ValueError("Presentation has too many slides")

    for slide_number, slide in enumerate(presentation.slides, start=1):
        parts.append(f"Slide {slide_number}")

        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text)

            if shape.has_table:
                for row in shape.table.rows:
                    parts.append(
                        " | ".join(cell.text for cell in row.cells)
                    )

    return "\n".join(parts)


def extract_ods(data):
    document = load_ods(io.BytesIO(data))
    parts = []

    for table in document.spreadsheet.getElementsByType(Table):
        parts.append(f"Sheet: {table.getAttribute('name')}")

        for row in table.getElementsByType(TableRow):
            values = []

            for cell in row.childNodes:
                if cell.qname not in (TableCell().qname, CoveredTableCell().qname):
                    continue

                value = teletype.extractText(cell)
                if value:
                    values.append(value)

            if values:
                parts.append(" | ".join(values))

    return "\n".join(parts)


def extract_eml(data):
    message = BytesParser(policy=policy.default).parsebytes(data)
    parts = []

    for header in ("subject", "from", "to", "cc"):
        value = message.get(header)
        if value:
            parts.append(f"{header}: {value}")

    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                try:
                    parts.append(part.get_content())
                except Exception:
                    raise ValueError("Could not decode email content")
    elif message.get_content_type() == "text/plain":
        parts.append(message.get_content())

    return "\n".join(parts)


def extract_zip(data, depth=0):
    if depth >= 2:
        raise ValueError("Nested archive depth exceeded")

    parts = []
    total_unpacked = 0
    file_count = 0

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue

            file_count += 1
            total_unpacked += item.file_size

            if file_count > MAX_ARCHIVE_FILES:
                raise ValueError("Archive contains too many files")

            if total_unpacked > MAX_ARCHIVE_UNPACKED:
                raise ValueError("Archive exceeds the extraction limit")

            if item.file_size > MAX_FILE_BYTES:
                raise ValueError("An archived file exceeds the size limit")

            if item.flag_bits & 0x1:
                raise ValueError("Encrypted archive entries are not supported")

            name = item.filename
            extension = os.path.splitext(name)[1].lower()

            if extension not in SUPPORTED_EXTENSIONS:
                continue

            content = archive.read(item)

            parts.append(
                f"\n--- Archive file: {name} ---\n"
                + extract_file(name, content, depth + 1)
            )

    return "\n".join(parts)


def extract_file(filename, data, depth=0):
    check_size(data)

    extension = os.path.splitext(filename)[1].lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {extension or 'unknown'}")

    if extension in TEXT_EXTENSIONS:
        text = extract_text_file(data)
    elif extension == ".pdf":
        text = extract_pdf(data)
    elif extension == ".docx":
        text = extract_docx(data)
    elif extension == ".xlsx":
        text = extract_xlsx(data)
    elif extension == ".pptx":
        text = extract_pptx(data)
    elif extension == ".ods":
        text = extract_ods(data)
    elif extension == ".eml":
        text = extract_eml(data)
    elif extension == ".zip":
        text = extract_zip(data, depth)

    return check_text(text)
