from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata
from zipfile import BadZipFile, ZipFile

from docx import Document
from pypdf import PdfReader


MAX_TEXT = 60_000
MAX_PDF_PAGES = 30
MAX_DOCX_CONTENT = 30 * 1024 * 1024

DOMAIN_KEYWORDS = {
    "Finance": {"finance": 3, "comptabilite": 3, "banque": 2, "audit": 2, "budget": 1},
    "Informatique": {"informatique": 3, "developpement": 2, "logiciel": 2, "python": 3, "reseau": 1},
    "Ingénierie": {"ingenieur": 2, "ingenierie": 3, "mecanique": 3, "industriel": 1, "electrique": 2},
    "Commerce": {"vente": 2, "commercial": 2, "marketing": 3, "client": 1, "negociation": 2},
    "Santé": {"sante": 3, "soin": 2, "medical": 2, "infirmier": 3, "clinique": 2},
}


@dataclass(frozen=True)
class ResumeClassification:
    domain: str
    skills: list[str]
    score: int
    confidence: float
    needs_review: bool


def classify_text(text: str) -> ResumeClassification:
    """Classify extracted text independently from the document format."""
    normalized = unicodedata.normalize("NFKD", text.casefold())
    tokens = set(re.findall(r"\b\w+\b", "".join(
        character for character in normalized if not unicodedata.combining(character)
    )))
    matches = {domain: tokens.intersection(weights) for domain, weights in DOMAIN_KEYWORDS.items()}
    scores = Counter({
        domain: sum(weights[word] for word in matches[domain])
        for domain, weights in DOMAIN_KEYWORDS.items()
    })
    (domain, top), (_, second) = scores.most_common(2)
    total = scores.total()
    confidence = top / total if total else 0.0
    needs_review = len(matches[domain]) < 2 or top == second or confidence < 0.5
    return ResumeClassification(
        domain="Autre" if needs_review else domain,
        skills=sorted(set().union(*matches.values())),
        score=min(100, top * 10),
        confidence=round(confidence, 2),
        needs_review=needs_review,
    )


def validate_resume_content(file, suffix):
    """Reject mismatched or oversized containers before accepting an upload."""
    try:
        if suffix == ".pdf":
            if not file.read(8).startswith(b"%PDF-"):
                raise ValueError("Le fichier ne contient pas un PDF.")
        elif suffix == ".docx":
            with ZipFile(file) as archive:
                entries = archive.infolist()
                if len(entries) > 512 or sum(entry.file_size for entry in entries) > MAX_DOCX_CONTENT:
                    raise ValueError("Le document Word est trop volumineux une fois décompressé.")
                if not {"[Content_Types].xml", "word/document.xml"}.issubset(archive.namelist()):
                    raise ValueError("Le fichier ne contient pas un document Word.")
        else:
            content = file.read().decode("utf-8-sig")
            if "\x00" in content or not content.strip():
                raise ValueError("Le CV texte doit être un fichier UTF-8 non vide.")
    except (BadZipFile, UnicodeDecodeError) as error:
        raise ValueError("Le contenu du CV ne correspond pas au format annoncé.") from error
    finally:
        file.seek(0)


def extract_resume_text(file, filename) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".txt":
        return file.read(MAX_TEXT * 4).decode("utf-8-sig", errors="ignore")[:MAX_TEXT]
    if suffix == ".docx":
        validate_resume_content(file, suffix)
        return _bounded_text(paragraph.text for paragraph in Document(file).paragraphs)
    if suffix == ".pdf":
        reader = PdfReader(file)
        if reader.is_encrypted:
            return ""
        return _bounded_text(page.extract_text() or "" for page in reader.pages[:MAX_PDF_PAGES])
    return ""


def _bounded_text(parts):
    chunks = []
    remaining = MAX_TEXT
    for part in parts:
        if remaining <= 0:
            break
        chunks.append(part[:remaining])
        remaining -= len(chunks[-1]) + 1
    return "\n".join(chunks)
