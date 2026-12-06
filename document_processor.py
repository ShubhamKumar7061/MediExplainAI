#Validate uploads and extract text. Everything stays in memory on this computer.
import io
import os
import re
import shutil

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 15
MAX_PIXELS = 40_000_000
ALLOWED = {"pdf", "jpg", "jpeg", "png"}


class DocumentError(Exception):
    """A problem with the document that is safe to show to the user."""


def validate(filename, data):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED:
        raise DocumentError("Unsupported file type. Please upload a PDF, JPG, JPEG or PNG file.")
    if not data:
        raise DocumentError("This file is empty.")
    if len(data) > MAX_BYTES:
        raise DocumentError("File is larger than the 10 MB limit.")
    signatures = {"pdf": b"%PDF", "png": b"\x89PNG", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff"}
    head = data[:1024] if ext == "pdf" else data[:8]
    ok = signatures[ext] in head if ext == "pdf" else head.startswith(signatures[ext])
    if not ok:
        raise DocumentError(f"The file content does not match the .{ext} extension, or the file is corrupted.")
    return ext


def _configure_tesseract():
    import pytesseract
    cmd = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if not cmd:
        for path in ("/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract"):
            if os.path.exists(path):
                cmd = path
                break
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    return pytesseract


def normalize_ocr_units(text):
    """Repair known English-OCR misreadings of the micro sign in units. Numbers are untouched."""
    text = re.sub(r"(?<![A-Za-z0-9])[yuµμpH]{1,2}IU(?=\s*/\s*m[Ll])", "µIU", text)
    text = re.sub(r"(?<=million)\s*/\s*[yuµμp]{1,2}Ll?(?![A-Za-z])", "/µL", text)
    text = re.sub(r"(?<=\s)[/7][yuµμp]{1,2}[Ll](?![A-Za-z])", "/µL", text)
    return re.sub(r"\(25-0H\)", "(25-OH)", text)


def ocr_image(image):
    pytesseract = _configure_tesseract()
    image = ImageOps.exif_transpose(image)  # respect phone camera rotation
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        background = Image.new("RGBA", image.size, "white")
        image = Image.alpha_composite(background, image)
    image = ImageOps.autocontrast(image.convert("L"))
    if image.width < 1600:
        scale = 1600 / image.width
        if image.width * image.height * scale * scale <= MAX_PIXELS:
            image = image.resize((1600, int(image.height * scale)), Image.LANCZOS)
    try:
        # psm 6 keeps table rows together; spaces are preserved for the lab parser
        text = pytesseract.image_to_string(
            image, lang="eng", config="--psm 6 -c preserve_interword_spaces=1", timeout=60)
        return normalize_ocr_units(text)
    except pytesseract.TesseractNotFoundError as exc:
        raise DocumentError("Tesseract OCR is not installed. On macOS run: brew install tesseract") from exc
    except RuntimeError as exc:
        raise DocumentError("OCR failed or timed out on this image.") from exc


def words_to_lines(words):
    """Rebuild visual rows from PDF words [(x0, y0, x1, y1, text, ...)].

    Plain PDF text extraction often puts each table cell on its own line, which
    breaks lab parsing, so words are grouped by vertical position instead.
    """
    rows = []
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        middle, height = (w[1] + w[3]) / 2, w[3] - w[1]
        if rows and abs(middle - rows[-1]["middle"]) <= height * 0.45:
            rows[-1]["words"].append(w)
        else:
            rows.append({"middle": middle, "words": [w]})
    lines = []
    for row in rows:
        line, previous = "", None
        for w in sorted(row["words"], key=lambda w: w[0]):
            if previous is not None:
                line += "   " if w[0] - previous[2] > (w[3] - w[1]) else " "
            line += w[4]
            previous = w
        lines.append(line)
    return "\n".join(lines)


def _extract_pdf(data):
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise DocumentError("PyMuPDF is not installed. Run: pip install -r requirements.txt") from exc
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentError("This PDF could not be opened. It may be corrupted.") from exc
    try:
        if doc.needs_pass:
            raise DocumentError("This PDF is password protected. Please upload an unlocked copy.")
        if doc.page_count == 0:
            raise DocumentError("This PDF has no pages.")
        if doc.page_count > MAX_PAGES:
            raise DocumentError(f"PDF has {doc.page_count} pages; the limit is {MAX_PAGES}.")
        pages, used_ocr = [], False
        for page in doc:
            text = words_to_lines(page.get_text("words"))
            if len(text.strip()) < 25:  # probably a scanned page
                zoom = min(300 / 72, (MAX_PIXELS / max(1, page.rect.width * page.rect.height)) ** 0.5)
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
                with Image.open(io.BytesIO(pix.tobytes("png"))) as image:
                    scanned = ocr_image(image)
                if len(scanned.strip()) > len(text.strip()):
                    text, used_ocr = scanned, True
            pages.append(text)
        method = "PyMuPDF + Tesseract OCR" if used_ocr else "PyMuPDF text extraction"
        return "\n".join(pages), method, doc.page_count
    except DocumentError:
        raise
    except Exception as exc:
        raise DocumentError("This PDF could not be read. It may be corrupted.") from exc
    finally:
        doc.close()


def process_document(filename, data):
    """Return {filename, text, method, pages}. Raises DocumentError."""
    ext = validate(filename, data)
    if ext == "pdf":
        text, method, pages = _extract_pdf(data)
    else:
        try:
            with Image.open(io.BytesIO(data)) as image:
                if image.width * image.height > MAX_PIXELS:
                    raise DocumentError("Image resolution is too large. Please upload a smaller image.")
                image.load()
                text, method, pages = ocr_image(image), "Tesseract OCR", 1
        except DocumentError:
            raise
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
            raise DocumentError("This image could not be read. It may be corrupted.") from exc
    text = text.replace("\x00", "").strip()
    if len(text) < 10 or not any(c.isalnum() for c in text):
        raise DocumentError("No readable text was found. Try a clearer scan or a text-based PDF.")
    return {"filename": os.path.basename(filename), "text": text, "method": method, "pages": pages}
