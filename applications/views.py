from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from jobs.models import JobOffer, JobStatus

from .forms import ApplicationForm
from .models import Application, ApplicationStatus


def _get_safe_next_url(request, fallback_url: str) -> str:
    raw_next = (
        request.POST.get("next")
        if request.method == "POST"
        else request.GET.get("next")
    )
    candidate = (raw_next or "").strip()

    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate

    return fallback_url


@login_required
def application_list(request):
    """Zeigt alle vorhandenen Bewerbungen inklusive Suche und Status-Filter an."""

    query = request.GET.get("q", "").strip()
    raw_status = request.GET.get("status", "").strip()

    valid_statuses = {
        value
        for value, _ in ApplicationStatus.choices
    }
    selected_status = (
        raw_status
        if raw_status in valid_statuses
        else ""
    )

    applications = (
        Application.objects
        .select_related(
            "job",
            "cv",
            "cover_letter",
        )
        .prefetch_related("certificates")
        .all()
    )

    if selected_status:
        applications = applications.filter(
            status=selected_status,
        )

    if query:
        applications = applications.filter(
            Q(job__title__icontains=query)
            | Q(job__company__icontains=query)
            | Q(job__location__icontains=query)
            | Q(notes__icontains=query)
        )

    context = {
        "applications": applications,
        "application_count": applications.count(),
        "query": query,
        "selected_status": selected_status,
        "statuses": ApplicationStatus.choices,
        "has_active_filters": bool(query or selected_status),
    }

    return render(
        request,
        "applications/application_list.html",
        context,
    )


@login_required
@require_POST
def application_create(request, job_pk):
    """Erstellt für ein Stellenangebot eine Bewerbung und öffnet die Bearbeitung."""

    job = get_object_or_404(
        JobOffer,
        pk=job_pk,
    )

    application, created = Application.objects.get_or_create(
        job=job,
    )

    if created:
        job.status = JobStatus.PREPARING

        job.save(
            update_fields=[
                "status",
                "updated_at",
            ]
        )

        messages.success(
            request,
            "Bewerbung wurde angelegt.",
        )
    else:
        messages.info(
            request,
            "Für diese Stelle existiert bereits eine Bewerbung.",
        )

    return redirect(
        "applications:update",
        pk=application.pk,
    )


@login_required
def application_update(request, pk):
    """Bearbeitet Status, Unterlagen, Zertifikate, Sendezeitpunkt und Notizen."""

    application = get_object_or_404(
        Application.objects
        .select_related(
            "job",
            "cv",
            "cover_letter",
        )
        .prefetch_related("certificates"),
        pk=pk,
    )

    default_redirect = reverse("applications:list")
    next_url = _get_safe_next_url(
        request,
        default_redirect,
    )

    if request.method == "POST":
        form = ApplicationForm(
            request.POST,
            instance=application,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Bewerbung wurde aktualisiert.",
            )

            return redirect(next_url)
    else:
        form = ApplicationForm(
            instance=application,
        )

    job_detail_url = reverse(
        "jobs:detail",
        args=[application.job_id],
    )

    context = {
        "form": form,
        "application": application,
        "grouped_certificates": form.get_grouped_certificates(),
        "next_url": next_url,
        "is_return_to_job": next_url == job_detail_url,
    }

    return render(
        request,
        "applications/application_form.html",
        context,
    )


@login_required
@require_POST
def application_delete(request, pk):
    """Löscht eine Bewerbung, ohne das zugehörige Stellenangebot zu verändern."""

    application = get_object_or_404(
        Application.objects.select_related("job"),
        pk=pk,
    )

    job_title = application.job.title
    application.delete()

    messages.success(
        request,
        f'Bewerbung für „{job_title}“ wurde gelöscht.',
    )

    return redirect("applications:list")
