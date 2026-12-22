"""PDF -> pages -> overlapping chunks. Chunks never cross pages, so page numbers stay exact."""
import logging
import re

from pypdf import PdfReader

from ..extensions import db
from ..models import Chunk, IndexStatus, PaperQuestion
from .questions import extract_questions


def split_words(text, size=120, overlap=30):
    words = text.split()
    for start in range(0, len(words), size - overlap):
        yield " ".join(words[start:start + size])
        if start + size >= len(words):
            break


def process(document, path):
    """Rebuild the chunks of one document. The caller commits."""
    try:
        pages = [p.extract_text() or "" for p in PdfReader(path).pages]
        chunks = [Chunk(page=number, text=piece)
                  for number, page_text in enumerate(pages, start=1)
                  for text in [page_text]
                  if len(re.findall(r"(?:\.\s?){6,}", text)) < 3  # skip contents pages
                  for piece in split_words(text)]
        questions = [PaperQuestion(page=n, text=q) for n, t in enumerate(pages, 1)
                     for q in extract_questions(t)] if document.doc_type == "Question paper" else []
        message = f"Searchable ({len(chunks)} chunks)" if chunks else "No text found (scanned PDF?)"
    except Exception:  # damaged or encrypted files must not crash the upload
        logging.getLogger(__name__).exception("Could not read document %s", document.id)
        chunks, questions, message = [], [], "Could not read this PDF"
    document.chunks = chunks
    document.questions = questions
    if not document.index_status:
        document.index_status = IndexStatus()
    document.index_status.message = message
