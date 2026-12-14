import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from google.auth.exceptions import RefreshError

from mail_import.providers.gmail import (
    GmailAuthRequiredError,
    GmailProvider,
)


class GmailProviderTests(SimpleTestCase):
    def test_build_service_is_cached_across_calls(self):
        with TemporaryDirectory() as tmp_dir:
            token_path = Path(tmp_dir) / "token.json"
            creds_path = Path(tmp_dir) / "creds.json"
            token_path.write_text("{}", encoding="utf-8")

            provider = GmailProvider(
                credentials_path=creds_path,
                token_path=token_path,
                interactive=False,
            )

            mock_creds = MagicMock(valid=True)
            mock_service = MagicMock()
            raw_bytes = b"Subject: Test\r\n\r\nHello"
            encoded = base64.urlsafe_b64encode(raw_bytes).decode("ascii").rstrip("=")

            mock_service.users().messages().list().execute.return_value = {
                "messages": [{"id": "m1"}],
            }
            mock_service.users().messages().get().execute.return_value = {
                "raw": encoded,
            }

            with (
                patch(
                    "mail_import.providers.gmail.Credentials.from_authorized_user_file",
                    return_value=mock_creds,
                ),
                patch(
                    "mail_import.providers.gmail.build",
                    return_value=mock_service,
                ) as build_mock,
            ):
                ids = list(provider.iter_message_ids(query="label:CareerHub/Jobs"))
                decoded = provider.get_raw_message("m1")

            self.assertEqual(ids, ["m1"])
            self.assertEqual(decoded, raw_bytes)
            self.assertEqual(build_mock.call_count, 1)

    def test_iter_message_ids_follows_pagination_up_to_max_results(self):
        with TemporaryDirectory() as tmp_dir:
            provider = GmailProvider(
                credentials_path=Path(tmp_dir) / "creds.json",
                token_path=Path(tmp_dir) / "token.json",
            )
            mock_service = MagicMock()
            list_resource = mock_service.users().messages().list
            list_resource.side_effect = [
                MagicMock(
                    execute=MagicMock(
                        return_value={
                            "messages": [{"id": "m1"}, {"id": "m2"}],
                            "nextPageToken": "page-2",
                        }
                    )
                ),
                MagicMock(
                    execute=MagicMock(
                        return_value={
                            "messages": [{"id": "m3"}, {"id": "m4"}],
                        }
                    )
                ),
            ]

            with patch.object(provider, "build_service", return_value=mock_service):
                ids = list(provider.iter_message_ids(query="label:CareerHub/Jobs", max_results=3))

            self.assertEqual(ids, ["m1", "m2", "m3"])

    def test_non_interactive_raises_auth_required_when_token_missing(self):
        with TemporaryDirectory() as tmp_dir:
            provider = GmailProvider(
                credentials_path=Path(tmp_dir) / "creds.json",
                token_path=Path(tmp_dir) / "missing-token.json",
                interactive=False,
            )

            with self.assertRaises(GmailAuthRequiredError):
                provider.authenticate()

    def test_non_interactive_raises_auth_required_on_refresh_error(self):
        with TemporaryDirectory() as tmp_dir:
            token_path = Path(tmp_dir) / "token.json"
            token_path.write_text("{}", encoding="utf-8")

            provider = GmailProvider(
                credentials_path=Path(tmp_dir) / "creds.json",
                token_path=token_path,
                interactive=False,
            )

            mock_creds = MagicMock(
                valid=False,
                expired=True,
                refresh_token="refresh-token",
            )
            mock_creds.refresh.side_effect = RefreshError("invalid_grant")

            with patch(
                "mail_import.providers.gmail.Credentials.from_authorized_user_file",
                return_value=mock_creds,
            ):
                with self.assertRaises(GmailAuthRequiredError):
                    provider.authenticate()

    def test_interactive_raises_file_not_found_when_credentials_missing(self):
        with TemporaryDirectory() as tmp_dir:
            provider = GmailProvider(
                credentials_path=Path(tmp_dir) / "missing-creds.json",
                token_path=Path(tmp_dir) / "missing-token.json",
                interactive=True,
            )

            with self.assertRaises(FileNotFoundError):
                provider.authenticate()
