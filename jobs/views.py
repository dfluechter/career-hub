from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from mail_import.providers.config import (
    MailProvider,
    get_newsletter_providers_for_mail_provider,
)

from .forms import JobOfferForm
from .models import JobCategory, JobOffer, JobStatus


@login_required
def job_list(request):
    jobs = JobOffer.objects.all()

    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    status = request.GET.get("status", "").strip()
    mailbox = request.GET.get("mailbox", "").strip()

    if query:
        jobs = jobs.filter(
            Q(title__icontains=query)
            | Q(company__icontains=query)
            | Q(location__icontains=query)
        )

    valid_categories = {value for value, _ in JobCategory.choices}

    if category in valid_categories:
        jobs = jobs.filter(category=category)

    valid_statuses = {value for value, _ in JobStatus.choices}

    if status in valid_statuses:
        jobs = jobs.filter(status=status)
    else:
        jobs = jobs.exclude(status=JobStatus.ARCHIVED)

    if mailbox:
        jobs = jobs.filter(source_mailbox=mailbox)

    mailboxes = (
        JobOffer.objects
        .exclude(source_mailbox="")
        .values_list("source_mailbox", flat=True)
        .distinct()
        .order_by("source_mailbox")
    )

    paginator = Paginator(jobs, 20)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    context = {
        "page_obj": page_obj,
        "job_count": paginator.count,
        "categories": JobCategory.choices,
        "statuses": JobStatus.choices,
        "mailboxes": mailboxes,
        "gmail_newsletter_providers": get_newsletter_providers_for_mail_provider(
            MailProvider.GMAIL,
        ),
        "filters": {
            "q": query,
            "category": category,
            "status": status,
            "mailbox": mailbox,
        },
    }

    return render(
        request,
        "jobs/job_list.html",
        context,
    )


@login_required
def job_create(request):
    """Legt ein manuelles Stellenangebot über die Web-UI an."""

    if request.method == "POST":
        form = JobOfferForm(request.POST)

        if form.is_valid():
            job = form.save()

            messages.success(
                request,
                f'Stellenangebot „{job.title}“ wurde angelegt.',
            )

            return redirect(
                "jobs:detail",
                pk=job.pk,
            )
    else:
        form = JobOfferForm()

    context = {
        "form": form,
        "page_title": "Stellenangebot anlegen",
        "page_subtitle": (
            "Erfasse ein Stellenangebot manuell — z. B. für "
            "Initiativbewerbungen, Direktkontakte oder Karriereseiten."
        ),
        "submit_label": "Stellenangebot speichern",
        "cancel_url": reverse("jobs:list"),
        "back_label": "← Zurück zu den Stellenangeboten",
    }

    return render(
        request,
        "jobs/job_form.html",
        context,
    )


@login_required
def job_detail(request, pk):
    job = get_object_or_404(
        JobOffer,
        pk=pk,
    )

    application = getattr(
        job,
        "application",
        None,
    )

    context = {
        "job": job,
        "application": application,
        "statuses": JobStatus.choices,
        "is_archived": job.status == JobStatus.ARCHIVED,
    }

    return render(
        request,
        "jobs/job_detail.html",
        context,
    )


@login_required
def job_update(request, pk):
    """Bearbeitet ein bestehendes Stellenangebot (manuell oder importiert)."""

    job = get_object_or_404(
        JobOffer,
        pk=pk,
    )

    if request.method == "POST":
        form = JobOfferForm(
            request.POST,
            instance=job,
        )

        if form.is_valid():
            updated_job = form.save()

            messages.success(
                request,
                f'Stellenangebot „{updated_job.title}“ wurde aktualisiert.',
            )

            return redirect(
                "jobs:detail",
                pk=updated_job.pk,
            )
    else:
        form = JobOfferForm(
            instance=job,
        )

    context = {
        "form": form,
        "job": job,
        "page_title": "Stellenangebot bearbeiten",
        "page_subtitle": (
            "Stammdaten korrigieren oder ergänzen. Technische "
            "Import-Metadaten (Postfach & E-Mail-ID) bleiben geschützt."
        ),
        "submit_label": "Änderungen speichern",
        "cancel_url": reverse(
            "jobs:detail",
            args=[job.pk],
        ),
        "back_label": "← Zurück zum Stellenangebot",
    }

    return render(
        request,
        "jobs/job_form.html",
        context,
    )


@login_required
@require_POST
def job_status_update(request, pk):
    job = get_object_or_404(
        JobOffer,
        pk=pk,
    )

    new_status = request.POST.get(
        "status",
        "",
    )

    valid_statuses = {
        value
        for value, _ in JobStatus.choices
    }

    if new_status not in valid_statuses:
        return HttpResponseBadRequest(
            "Ungültiger Status."
        )

    job.status = new_status

    job.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    messages.success(
        request,
        "Status wurde aktualisiert.",
    )

    return redirect(
        "jobs:detail",
        pk=job.pk,
    )


@login_required
@require_POST
def job_toggle_archive(request, pk):
    """Archiviert ein Stellenangebot oder stellt es aus dem Archiv wieder her."""

    job = get_object_or_404(
        JobOffer,
        pk=pk,
    )

    if job.status == JobStatus.ARCHIVED:
        has_application = getattr(job, "application", None) is not None
        job.status = (
            JobStatus.PREPARING
            if has_application
            else JobStatus.NEW
        )
        message = (
            f'Stellenangebot „{job.title}“ wurde wiederhergestellt.'
        )
    else:
        job.status = JobStatus.ARCHIVED
        message = (
            f'Stellenangebot „{job.title}“ wurde archiviert.'
        )

    job.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    messages.success(
        request,
        message,
    )

    return redirect(
        "jobs:detail",
        pk=job.pk,
    )
