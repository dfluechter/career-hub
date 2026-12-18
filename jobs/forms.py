from uuid import uuid4

from django import forms
from django.utils import timezone

from .models import JobOffer


INPUT_CLASSES = (
    "w-full rounded-lg border border-slate-700 "
    "bg-slate-950 px-3 py-2.5 text-sm text-slate-100 "
    "placeholder:text-slate-600 "
    "focus:border-blue-500 focus:outline-none"
)


class JobOfferForm(forms.ModelForm):
    received_at = forms.DateTimeField(
        label="Eingegangen am",
        required=False,
        input_formats=[
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%dT%H:%M:%S",
        ],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={
                "type": "datetime-local",
                "class": INPUT_CLASSES,
            },
        ),
    )

    class Meta:
        model = JobOffer
        fields = (
            "title",
            "company",
            "location",
            "category",
            "status",
            "job_url",
            "source",
            "received_at",
        )
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "z. B. Software Entwickler Python (m/w/d)",
                }
            ),
            "company": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "z. B. Muster GmbH",
                }
            ),
            "location": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "z. B. Lippstadt / Remote",
                }
            ),
            "category": forms.Select(
                attrs={
                    "class": INPUT_CLASSES,
                }
            ),
            "status": forms.Select(
                attrs={
                    "class": INPUT_CLASSES,
                }
            ),
            "job_url": forms.URLInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "https://...",
                }
            ),
            "source": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "z. B. manual, Karriereseite, Empfehlung",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if not self.is_bound:
            if self.instance.pk:
                if self.instance.received_at:
                    self.initial["received_at"] = timezone.localtime(
                        self.instance.received_at
                    ).strftime("%Y-%m-%dT%H:%M")
            else:
                self.initial.setdefault("source", "manual")
                self.initial.setdefault(
                    "received_at",
                    timezone.localtime(timezone.now()).strftime("%Y-%m-%dT%H:%M"),
                )

    def clean_title(self) -> str:
        return self.cleaned_data["title"].strip()

    def clean_company(self) -> str:
        return self.cleaned_data.get("company", "").strip()

    def clean_location(self) -> str:
        return self.cleaned_data.get("location", "").strip()

    def clean_source(self) -> str:
        return self.cleaned_data.get("source", "").strip()

    def clean_received_at(self):
        received_at = self.cleaned_data.get("received_at")
        if received_at is not None:
            return received_at

        if self.instance.pk and self.instance.received_at:
            return self.instance.received_at

        return timezone.now()

    def save(self, commit: bool = True):
        job = super().save(commit=False)

        if not job.pk:
            job.source_message_id = f"manual:{uuid4()}"
            job.source_mailbox = ""
            if not job.source:
                job.source = "manual"

        if job.received_at is None:
            job.received_at = timezone.now()

        if commit:
            job.save()

        return job
