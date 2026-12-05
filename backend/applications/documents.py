from pathlib import PurePosixPath

from django.http import FileResponse, Http404


def private_document_response(application, document_type):
    if document_type not in {"cv", "photo"}:
        raise Http404
    document = getattr(application, document_type)
    if not document:
        raise Http404
    try:
        file = document.open("rb")
    except FileNotFoundError as error:
        raise Http404 from error
    response = FileResponse(
        file,
        as_attachment=True,
        filename=PurePosixPath(document.name).name,
        content_type="application/octet-stream",
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
