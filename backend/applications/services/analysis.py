import logging
from zipfile import BadZipFile

from django.db import close_old_connections, connections, transaction
from docx.opc.exceptions import OpcError
from lxml.etree import XMLSyntaxError
from pypdf.errors import PyPdfError

from applications.models import Application, CVAnalysis
from config.background import executor
from workflow.services import transition_application

from .classification import classify_text, extract_resume_text


logger = logging.getLogger(__name__)


def analyze_application(application_id):
    application = Application.objects.filter(
        pk=application_id, status=Application.Status.SUBMITTED
    ).first()
    if application is None:
        return

    cv_name = application.cv.name
    try:
        with application.cv.open("rb") as file:
            text = extract_resume_text(file, cv_name).replace("\x00", "")
    except (FileNotFoundError, ValueError, BadZipFile, PyPdfError, OpcError, XMLSyntaxError):
        text = ""
    result = classify_text(text)

    with transaction.atomic():
        current = Application.objects.select_for_update().filter(pk=application_id).first()
        if current is None or current.status != Application.Status.SUBMITTED or current.cv.name != cv_name:
            return
        CVAnalysis.objects.update_or_create(
            application=current,
            defaults={
                "domain": result.domain,
                "skills": result.skills,
                "score": result.score,
                "extracted_text": text,
            },
        )
        current.resume_domain = "À vérifier" if result.needs_review else result.domain
        current.classification_confidence = result.confidence
        current.save(update_fields=["resume_domain", "classification_confidence"])
        transition_application(
            current, status=Application.Status.REVIEW if result.needs_review else Application.Status.ANALYZED
        )


def _run_analysis(application_id):
    close_old_connections()
    try:
        analyze_application(application_id)
    except Exception:
        logger.error("Analyse du CV interrompue pour le dossier %s.", application_id)
    finally:
        connections.close_all()


def enqueue_cv_analysis(application_id):
    executor.submit(_run_analysis, application_id)
