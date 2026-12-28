from docx import Document
from pypdf import PdfReader

from backend.core.config import get_secret
from backend.core.exceptions import ProviderError
from backend.core.logging_config import log_provider_failure

ERROR_MESSAGES = {
    "E1": "Please type your name so I know what to call you.",
    "E2": "Please type the role you are applying for.",
    "E3": "Please upload your resume as a PDF or DOCX file.",
    "E4": (
        "I couldn't find enough readable text in that document. It may be scanned "
        "or empty. Please upload a document with selectable text."
    ),
    "E5": (
        "I couldn't open that document. It may be damaged or password-protected. "
        "Please try another file."
    ),
    "E6": (
        "A required API key is missing. Open your .env file, add {KEY_NAME}, "
        "and restart the app."
    ),
    "E7": (
        "The AI could not write your questions right now. Please wait a moment "
        "and click Try again."
    ),
    "E8": (
        "The AI could not score your interview right now. Your answers are kept "
        "for this session. Please wait a moment and click Try again."
    ),
    "E9": (
        "The free avatar minutes for this month are used up. You can still "
        "practise in Text mode."
    ),
    "E10": (
        "The video interviewer could not start right now. You can try again, "
        "or use Text mode."
    ),
    "E11": (
        "The Beyond Presence key was not accepted. Check BEY_API_KEY in your "
        ".env file."
    ),
    "E12": (
        "I couldn't get the interview transcript. Please wait a few seconds and "
        "click Try again, or use Text mode."
    ),
    "E13": (
        "I didn't hear any answers in the interview. You can try the video "
        "interview again or use Text mode."
    ),
    "E14": "Please answer at least one question before submitting.",
    "E15": "That resume is larger than 5 MB. Please upload a smaller file.",
    "UNEXPECTED": "Something went wrong. Please click Start over and try again.",
}

MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024


# This reads a secret from the environment or Streamlit deployment settings.
def get_key(name):
    value = get_secret(name)
    if value:
        return value
    provider = "beyond_presence" if name in (
        "BEY_API_KEY",
        "BEYOND_PRESENCE_API_KEY",
    ) else "groq"
    error = ProviderError(
        provider,
        "missing_credentials",
        ERROR_MESSAGES["E6"].format(KEY_NAME=name),
    )
    log_provider_failure(
        provider, error.category, error, operation="credential_lookup"
    )
    raise error


# This extracts text from a DOCX in memory, including table cells.
def _read_docx(uploaded_file):
    document = Document(uploaded_file)
    text_parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            text_parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n\n".join(text_parts)


# This reads a PDF or DOCX in memory and returns its usable text.
def read_resume(uploaded_file):
    filename = str(getattr(uploaded_file, "name", ""))
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if extension not in ("pdf", "docx"):
        raise ValueError(ERROR_MESSAGES["E3"])
    size = getattr(uploaded_file, "size", None)
    if size is None:
        try:
            position = uploaded_file.tell()
            uploaded_file.seek(0, 2)
            size = uploaded_file.tell()
            uploaded_file.seek(position)
        except (AttributeError, OSError, TypeError):
            raise ValueError(ERROR_MESSAGES["E5"]) from None
    try:
        size = int(size)
    except (TypeError, ValueError):
        raise ValueError(ERROR_MESSAGES["E5"]) from None
    if size < 0:
        raise ValueError(ERROR_MESSAGES["E5"])
    if size > MAX_RESUME_SIZE_BYTES:
        raise ValueError(ERROR_MESSAGES["E15"])
    try:
        if extension == "pdf":
            # Encrypted files cannot be read without asking the user for a password.
            reader = PdfReader(uploaded_file)
            if reader.is_encrypted:
                raise ValueError(ERROR_MESSAGES["E5"])
            # Extract every page in memory; the file is never written to disk.
            text = "\n\n".join(
                page.extract_text() or "" for page in reader.pages
            ).strip()
        else:
            text = _read_docx(uploaded_file).strip()
    except Exception:
        raise ValueError(ERROR_MESSAGES["E5"]) from None
    if len(text) < 100:
        raise ValueError(ERROR_MESSAGES["E4"])
    # Keep prompts small enough for quick interview generation.
    return text[:6000]


# This makes a single-line value safe to include in a prompt.
def clean_one_line(text, max_length):
    return " ".join(str(text).split())[:max_length].strip()
