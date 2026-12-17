from django import forms
from django.db.models import Q
from django.utils import timezone

from certificates.models import Certificate, CertificateCategory
from documents.models import Document, DocumentType

from .models import Application, ApplicationStatus


INPUT_CLASSES = (
    "w-full rounded-lg border border-slate-700 "
    "bg-slate-950 px-3 py-2.5 text-sm text-slate-100 "
    "focus:border-blue-500 focus:outline-none"
)


class DocumentChoiceField(forms.ModelChoiceField):
    """Kennzeichnet bereits zugeordnete, aber inzwischen inaktive Dokumente."""

    def label_from_instance(self, obj: Document) -> str:
        if not obj.active:
            return f"{obj.title} (inaktiv)"

        return obj.title


class ApplicationForm(forms.ModelForm):
    cv = DocumentChoiceField(
        queryset=Document.objects.none(),
        required=False,
        label="Lebenslauf",
        empty_label="— Kein Lebenslauf zugeordnet —",
        widget=forms.Select(
            attrs={
                "class": INPUT_CLASSES,
            }
        ),
    )

    cover_letter = DocumentChoiceField(
        queryset=Document.objects.none(),
        required=False,
        label="Anschreiben",
        empty_label="— Kein Anschreiben zugeordnet —",
        widget=forms.Select(
            attrs={
                "class": INPUT_CLASSES,
            }
        ),
    )

    certificates = forms.ModelMultipleChoiceField(
        queryset=Certificate.objects.none(),
        required=False,
        label="Zertifikate",
        widget=forms.CheckboxSelectMultiple(),
    )

    submitted_at = forms.DateTimeField(
        label="Beworben am",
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
        model = Application
        fields = (
            "status",
            "cv",
            "cover_letter",
            "certificates",
            "submitted_at",
            "notes",
        )
        widgets = {
            "status": forms.Select(
                attrs={
                    "class": INPUT_CLASSES,
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": INPUT_CLASSES,
                    "rows": 5,
                    "placeholder": (
                        "Optionale Notizen zu Ansprechpartnern, "
                        "Gesprächsterminen, Gehaltswunsch oder Rückmeldungen"
                    ),
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        cv_filter = Q(active=True)
        if self.instance.pk and self.instance.cv_id:
            cv_filter |= Q(pk=self.instance.cv_id)

        self.fields["cv"].queryset = (
            Document.objects
            .filter(document_type=DocumentType.CV)
            .filter(cv_filter)
            .order_by("-active", "-updated_at")
        )

        cover_letter_filter = Q(active=True)
        if self.instance.pk and self.instance.cover_letter_id:
            cover_letter_filter |= Q(pk=self.instance.cover_letter_id)

        self.fields["cover_letter"].queryset = (
            Document.objects
            .filter(document_type=DocumentType.COVER_LETTER)
            .filter(cover_letter_filter)
            .order_by("-active", "-updated_at")
        )

        assigned_certificate_ids = (
            list(
                self.instance.certificates.values_list(
                    "pk",
                    flat=True,
                )
            )
            if self.instance.pk
            else []
        )

        certificate_filter = Q(active=True)
        if assigned_certificate_ids:
            certificate_filter |= Q(pk__in=assigned_certificate_ids)

        self.fields["certificates"].queryset = (
            Certificate.objects
            .filter(certificate_filter)
            .distinct()
            .order_by("-issued_at", "title")
        )

        self._assigned_certificate_ids = assigned_certificate_ids

        if (
            not self.is_bound
            and self.instance.pk
            and self.instance.submitted_at
        ):
            self.initial["submitted_at"] = timezone.localtime(
                self.instance.submitted_at
            ).strftime("%Y-%m-%dT%H:%M")

    def get_grouped_certificates(self) -> list[dict]:
        """Gruppiert auswählbare Zertifikate nach CertificateCategory."""

        if self.is_bound:
            selected_ids = {
                str(value)
                for value in self.data.getlist(
                    self.add_prefix("certificates")
                )
            }
        else:
            selected_ids = {
                str(pk)
                for pk in self._assigned_certificate_ids
            }

        today = timezone.localdate()
        certificates_by_category: dict[str, list[dict]] = {}

        for certificate in self.fields["certificates"].queryset:
            certificates_by_category.setdefault(
                certificate.category,
                [],
            ).append(
                {
                    "certificate": certificate,
                    "is_selected": str(certificate.pk) in selected_ids,
                    "is_expired": bool(
                        certificate.expires_at
                        and certificate.expires_at < today
                    ),
                }
            )

        groups: list[dict] = []
        for category_value, category_label in CertificateCategory.choices:
            items = certificates_by_category.get(category_value)
            if items:
                groups.append(
                    {
                        "category_value": category_value,
                        "category_label": category_label,
                        "items": items,
                    }
                )

        return groups

    def save(self, commit: bool = True):
        application = super().save(commit=False)

        if (
            application.status == ApplicationStatus.SUBMITTED
            and application.submitted_at is None
        ):
            application.submitted_at = timezone.now()

        if commit:
            application.save()
            self.save_m2m()

        return application
