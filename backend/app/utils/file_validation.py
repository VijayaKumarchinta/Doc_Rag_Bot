ALLOWED_MIMETYPES = {
    'application/pdf',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/vnd.ms-excel',
    'text/csv',
}

_GENERIC_MIMETYPES = {
    '',
    'application/octet-stream',
    'binary/octet-stream',
    'text/plain',
}

ALLOWED_EXTENSIONS = {'.pdf', '.xlsx', '.xls', '.csv'}

class ValidationError(ValueError):
    """Raised when a file fails validation. Message is user-safe."""

def _normalise_mimetype(mimetype):
    return (mimetype or '').split(';', 1)[0].strip().lower()

def validate_upload(filename, content_length, mimetype, max_bytes):
    if not filename or '.' not in filename:
        raise ValidationError('File must have an extension (.pdf, .xlsx, .xls, .csv)')
    ext = '.' + filename.rsplit('.', 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(f'Unsupported file type: {ext}. Allowed: pdf, xlsx, xls, csv')

    mimetype = _normalise_mimetype(mimetype)
    if mimetype and mimetype not in ALLOWED_MIMETYPES and mimetype not in _GENERIC_MIMETYPES:
        raise ValidationError(f'Unsupported file type: {mimetype}. Allowed: pdf, xlsx, xls, csv')

    if content_length is None or content_length <= 0:
        raise ValidationError('File is empty')
    if content_length > max_bytes:
        raise ValidationError(
            f'File exceeds the maximum size ({max_bytes // (1024 * 1024)} MB)'
        )
    return ext
