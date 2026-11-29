import pymupdf

from .normalizer import clean_pdf_page_text, text_segment

# PyMuPDF writes "Could not get FontBBox ..." to stderr for PDFs with malformed
# font boxes. It is not a Python warning (so warnings.filterwarnings did not
# silence it) and the old filter has been removed; quiet the MuPDF channel once
# instead. Real errors are still reported.
pymupdf.TOOLS.mupdf_display_warnings(False)

def parse_pdf(path, *, document_id, source_file):
    segments = []
    try:
        document = pymupdf.open(path)
    except Exception as error:
        # PyMuPDF's message contains the internal upload path; users must get a
        # readable reason instead.
        raise ValueError(
            'The file could not be opened as a PDF. It may be corrupted or '
            'protected by a password.'
        ) from error

    with document as doc:
        for i, page in enumerate(doc, start=1):
            text = clean_pdf_page_text(page.get_text('text'))
            if not text:
                continue
            segments.append(text_segment(  # noqa: F841 - text_segment is the contract chunker expects
                text,
                document_id=document_id,
                source_file=source_file,
                file_type='pdf',
                page_number=i,
                chunk_index=i - 1,
            ))
    return segments