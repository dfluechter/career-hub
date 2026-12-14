import base64
from pathlib import Path
from typing import Iterator

from django.conf import settings
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
]


class GmailAuthRequiredError(RuntimeError):
    """Wird ausgelöst, wenn non-interaktiv kein gültiges OAuth-Token vorliegt."""


class GmailProvider:
    def __init__(
        self,
        *,
        credentials_path: Path | None = None,
        token_path: Path | None = None,
        interactive: bool = True,
    ):
        self.credentials_path = Path(
            credentials_path
            if credentials_path is not None
            else settings.GMAIL_CREDENTIALS_PATH
        )
        self.token_path = Path(
            token_path
            if token_path is not None
            else settings.GMAIL_TOKEN_PATH
        )
        self.interactive = interactive
        self._service = None

    def authenticate(self):
        credentials = None

        if self.token_path.exists():
            credentials = Credentials.from_authorized_user_file(
                str(self.token_path),
                SCOPES,
            )

        if not credentials or not credentials.valid:
            refreshed = False

            if (
                credentials
                and credentials.expired
                and credentials.refresh_token
            ):
                try:
                    credentials.refresh(Request())
                    refreshed = True
                except RefreshError as error:
                    if not self.interactive:
                        raise GmailAuthRequiredError(
                            "Das Gmail-OAuth-Token ist abgelaufen oder widerrufen. "
                            "Bitte führe einmalig 'uv run python manage.py import_gmail_jobs' aus."
                        ) from error

                    credentials = None

            if not refreshed and (not credentials or not credentials.valid):
                if not self.interactive:
                    raise GmailAuthRequiredError(
                        "Kein gültiges Gmail-OAuth-Token vorhanden. "
                        "Bitte führe einmalig 'uv run python manage.py import_gmail_jobs' aus."
                    )

                if not self.credentials_path.exists():
                    raise FileNotFoundError(
                        "Gmail OAuth credentials nicht gefunden: "
                        f"{self.credentials_path}"
                    )

                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.credentials_path),
                    SCOPES,
                )

                credentials = flow.run_local_server(
                    port=0,
                )

            self.token_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            self.token_path.write_text(
                credentials.to_json(),
                encoding="utf-8",
            )

        return credentials

    def build_service(self, *, force_refresh: bool = False):
        if self._service is None or force_refresh:
            credentials = self.authenticate()
            self._service = build(
                "gmail",
                "v1",
                credentials=credentials,
            )

        return self._service

    def iter_message_ids(
        self,
        *,
        query: str = "",
        max_results: int = 25,
    ) -> Iterator[str]:
        if max_results <= 0:
            return

        service = self.build_service()
        remaining = max_results
        page_token: str | None = None

        while remaining > 0:
            batch_size = min(remaining, 100)
            request_kwargs = {
                "userId": "me",
                "q": query or None,
                "maxResults": batch_size,
            }
            if page_token:
                request_kwargs["pageToken"] = page_token

            response = (
                service.users()
                .messages()
                .list(**request_kwargs)
                .execute()
            )

            messages = response.get("messages", [])
            if not messages:
                break

            for message in messages:
                message_id = message.get("id")
                if message_id:
                    yield message_id
                    remaining -= 1
                    if remaining <= 0:
                        break

            page_token = response.get("nextPageToken")
            if not page_token:
                break

    def get_raw_message(
        self,
        message_id: str,
    ) -> bytes:
        service = self.build_service()

        response = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=message_id,
                format="raw",
            )
            .execute()
        )

        encoded_message = response["raw"]

        padding = "=" * (
            -len(encoded_message) % 4
        )

        return base64.urlsafe_b64decode(
            encoded_message + padding
        )
