from io import BytesIO

import pytest
from docx import Document

from utils import helpers
from utils.helpers import MAX_RESUME_SIZE_BYTES, read_resume


class UploadedFile(BytesIO):
    def __init__(self, content, name, include_size=True):
        super().__init__(content)
        self.name = name
        if include_size:
            self.size = len(content)


def _docx_upload():
    document = Document()
    document.add_paragraph("Resume summary " * 20)
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Skills and experience " * 10
    content = BytesIO()
    document.save(content)
    return UploadedFile(content.getvalue(), "candidate.docx")


def test_read_resume_extracts_docx_paragraphs_and_tables():
    text = read_resume(_docx_upload())

    assert "Resume summary" in text
    assert "Skills and experience" in text


def test_read_resume_keeps_existing_pdf_extraction(monkeypatch):
    class Page:
        def extract_text(self):
            return "Candidate experience " * 10

    class Reader:
        is_encrypted = False
        pages = [Page()]

    monkeypatch.setattr(helpers, "PdfReader", lambda _: Reader())

    assert "Candidate experience" in read_resume(
        UploadedFile(b"pdf bytes", "candidate.pdf")
    )


def test_read_resume_rejects_unsupported_type():
    with pytest.raises(ValueError, match="PDF or DOCX"):
        read_resume(UploadedFile(b"content", "candidate.txt"))


def test_read_resume_rejects_oversize_upload_before_parsing(monkeypatch):
    parse_pdf = lambda _: pytest.fail("oversize file was parsed")
    monkeypatch.setattr(helpers, "PdfReader", parse_pdf)
    uploaded_file = UploadedFile(
        b"x" * (MAX_RESUME_SIZE_BYTES + 1), "candidate.pdf", include_size=False
    )

    with pytest.raises(ValueError, match="larger than 5 MB"):
        read_resume(uploaded_file)


def test_read_resume_rejects_encrypted_pdf(monkeypatch):
    class Reader:
        is_encrypted = True
        pages = []

    monkeypatch.setattr(helpers, "PdfReader", lambda _: Reader())

    with pytest.raises(ValueError, match="couldn't open that document"):
        read_resume(UploadedFile(b"pdf bytes", "candidate.pdf"))


def test_read_resume_rejects_corrupted_pdf(monkeypatch):
    def fail_to_parse(uploaded_file):
        assert uploaded_file.name == "candidate.pdf"
        raise ValueError("private parser detail")

    monkeypatch.setattr(helpers, "PdfReader", fail_to_parse)

    with pytest.raises(ValueError, match="couldn't open that document") as raised:
        read_resume(UploadedFile(b"pdf bytes", "candidate.pdf"))

    assert "private parser detail" not in str(raised.value)


def test_read_resume_rejects_non_pdf_content_with_pdf_extension():
    with pytest.raises(ValueError, match="couldn't open that document"):
        read_resume(UploadedFile(b"not a PDF document", "disguised.pdf"))


def test_read_resume_rejects_corrupted_docx():
    with pytest.raises(ValueError, match="couldn't open that document"):
        read_resume(UploadedFile(b"not a docx", "candidate.docx"))


def test_read_resume_rejects_documents_with_too_little_text(monkeypatch):
    class Page:
        def extract_text(self):
            return "too short"

    class Reader:
        is_encrypted = False
        pages = [Page()]

    monkeypatch.setattr(helpers, "PdfReader", lambda _: Reader())

    with pytest.raises(ValueError, match="couldn't find enough readable text"):
        read_resume(UploadedFile(b"pdf bytes", "candidate.pdf"))


def test_read_resume_rejects_empty_pdf(monkeypatch):
    class Page:
        def extract_text(self):
            return ""

    class Reader:
        is_encrypted = False
        pages = [Page()]

    monkeypatch.setattr(helpers, "PdfReader", lambda _: Reader())

    with pytest.raises(ValueError, match="couldn't find enough readable text"):
        read_resume(UploadedFile(b"pdf bytes", "empty.pdf"))


def test_read_resume_rejects_empty_docx():
    document = Document()
    content = BytesIO()
    document.save(content)

    with pytest.raises(ValueError, match="couldn't find enough readable text"):
        read_resume(UploadedFile(content.getvalue(), "empty.docx"))
