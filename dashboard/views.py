from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from applications.models import Application
from certificates.models import Certificate
from documents.models import Document, DocumentType
from jobs.models import JobOffer, JobStatus


@login_required
def dashboard(request):
    active_jobs = JobOffer.objects.exclude(
        status=JobStatus.ARCHIVED,
    )

    context = {
        "job_count": active_jobs.count(),
        "application_count": Application.objects.count(),
        "document_count": Document.objects.count(),
        "certificate_count": Certificate.objects.count(),
        "cv_count": Document.objects.filter(
            document_type=DocumentType.CV,
            active=True,
        ).count(),
        "cover_letter_count": Document.objects.filter(
            document_type=DocumentType.COVER_LETTER,
            active=True,
        ).count(),
        "latest_jobs": active_jobs[:5],
    }

    return render(
        request,
        "dashboard/index.html",
        context,
    )
