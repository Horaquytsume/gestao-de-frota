"""Testes locais de Gmail API/OAuth; toda a rede é simulada."""
import base64
import io
import json
import tempfile
import unittest
from email import message_from_bytes
from pathlib import Path
from unittest.mock import patch

import enviar_email as sender


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
        return False


class SendReportTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.recipient = "owner@example.test"
        self.env = {
            "GMAIL_CLIENT_ID": "fake-client-id",
            "GMAIL_CLIENT_SECRET": "fake-client-secret",
            "GMAIL_REFRESH_TOKEN": "fake-refresh-token",
            "GMAIL_RECIPIENT": self.recipient,
        }

    def write_report(self, filename, body="Relatório de teste"):
        (self.root / filename).write_text(body, encoding="utf-8")

    @staticmethod
    def response(value):
        return FakeResponse(json.dumps(value).encode("utf-8"))

    def test_success_sends_valid_mime_to_fixed_recipient_via_https(self):
        hostile_body = "Resumo\nTo: attacker@example.invalid\nBcc: attacker@example.invalid\n\nTexto"
        self.write_report("resposta-issue.md", hostile_body)
        with patch.object(sender, "_open_https", side_effect=[
            self.response({"access_token": "simulated-bearer", "token_type": "Bearer", "scope": sender.SEND_SCOPE}),
            self.response({"id": "simulated-message-id"}),
        ]) as transport:
            sender.send_report("duvida", environ=self.env, base_dir=self.root)

        self.assertEqual(transport.call_count, 2)
        token_req, send_req = [call.args[0] for call in transport.call_args_list]
        self.assertEqual(token_req.full_url, sender.TOKEN_URL)
        self.assertEqual(token_req.get_method(), "POST")
        self.assertIn("grant_type=refresh_token", token_req.data.decode("ascii"))
        self.assertEqual(send_req.full_url, sender.SEND_URL)
        self.assertEqual(send_req.get_method(), "POST")
        self.assertEqual(send_req.get_header("Authorization"), "Bearer simulated-bearer")
        self.assertEqual([call.args[1] for call in transport.call_args_list], [sender.HTTP_TIMEOUT] * 2)
        envelope = json.loads(send_req.data.decode("utf-8"))
        mime = message_from_bytes(base64.urlsafe_b64decode(envelope["raw"]))
        self.assertEqual(mime["To"], self.recipient)
        self.assertEqual(mime["From"], self.recipient)
        self.assertEqual(mime["Subject"], "Atualizacao privada")
        self.assertEqual(mime.get_payload(decode=True).decode("utf-8").rstrip("\n"), hostile_body)
        # Conteúdo da issue fica dentro do corpo MIME; não cria cabeçalhos extras.
        self.assertEqual(len(mime.get_all("Bcc", [])), 0)

    def test_token_response_without_scope_is_accepted_but_scope_extras_fail_closed(self):
        self.write_report("revisao-codigo.md")
        with patch.object(sender, "_open_https", side_effect=[
            self.response({"access_token": "fake", "token_type": "Bearer"}),
            self.response({"id": "ok"}),
        ]):
            sender.send_report("revisao", environ=self.env, base_dir=self.root)

        for scope in (
            "https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.readonly",
            "",
            [sender.SEND_SCOPE],
        ):
            with self.subTest(scope=scope):
                with patch.object(sender, "_open_https", return_value=self.response({
                    "access_token": "fake", "scope": scope,
                })) as transport:
                    with self.assertRaises(sender.DeliveryError):
                        sender.send_report("revisao", environ=self.env, base_dir=self.root)
                    self.assertEqual(transport.call_count, 1)

    def test_report_types_map_to_fixed_files_and_subjects(self):
        for report_type, (filename, subject) in sender.REPORTS.items():
            with self.subTest(report_type=report_type):
                self.write_report(filename, "conteudo")
                with patch.object(sender, "_open_https", side_effect=[
                    self.response({"access_token": "fake"}), self.response({"id": "ok"}),
                ]) as transport:
                    sender.send_report(report_type, environ=self.env, base_dir=self.root)
                api_req = transport.call_args_list[1].args[0]
                mime = message_from_bytes(base64.urlsafe_b64decode(json.loads(api_req.data)["raw"]))
                self.assertEqual(mime["Subject"], subject)
                self.assertEqual(mime["To"], self.recipient)
                self.assertEqual(mime.get_payload(decode=True).decode("utf-8").strip(), "conteudo")

    def test_missing_each_configuration_value_fails_before_network(self):
        for missing in self.env:
            env = dict(self.env)
            del env[missing]
            with self.subTest(missing=missing):
                with patch.object(sender, "_open_https") as transport:
                    with self.assertRaisesRegex(sender.DeliveryError, "Configuração Gmail incompleta"):
                        sender.send_report("duvida", environ=env, base_dir=self.root)
                    transport.assert_not_called()

    def test_invalid_injected_recipient_fails_before_network(self):
        self.write_report("resposta-issue.md")
        for address in ("owner@example.test\r\nBcc: bad@invalid.test", "x" * 300, "not-an-address"):
            with self.subTest(address=address):
                env = dict(self.env, GMAIL_RECIPIENT=address)
                with patch.object(sender, "_open_https") as transport:
                    with self.assertRaisesRegex(sender.DeliveryError, "Destinatário Gmail inválido"):
                        sender.send_report("duvida", environ=env, base_dir=self.root)
                    transport.assert_not_called()

    def test_token_and_service_exceptions_are_sanitized(self):
        self.write_report("relatorio-visitas.json")
        # A exceção pode conter URL, corpo, endereço ou token.
        for failure in (RuntimeError("private-refresh-token-and-body"),):
            with patch.object(sender, "_open_https", side_effect=failure):
                with self.assertRaises(sender.DeliveryError) as caught:
                    sender.send_report("visitas", environ=self.env, base_dir=self.root)
                self.assertEqual(str(caught.exception), "Falha segura no envio do relatório.")
                self.assertNotIn("private-refresh-token-and-body", str(caught.exception))

        with patch.object(sender, "_open_https", side_effect=[
            self.response({"access_token": "private-token"}),
            RuntimeError("private body and private-token"),
        ]):
            with self.assertRaisesRegex(sender.DeliveryError, "Falha segura") as caught:
                sender.send_report("visitas", environ=self.env, base_dir=self.root)
            self.assertNotIn("private-token", str(caught.exception))

    def test_malformed_token_response_extra_scope_and_missing_message_id_fail(self):
        self.write_report("resposta-issue.md")
        invalid_responses = [
            self.response({"access_token": ""}),
            self.response({"access_token": "fake", "token_type": "Basic"}),
            FakeResponse(b"not-json"),
        ]
        for response in invalid_responses:
            with self.subTest(response=response):
                with patch.object(sender, "_open_https", return_value=response):
                    with self.assertRaises(sender.DeliveryError):
                        sender.send_report("duvida", environ=self.env, base_dir=self.root)

        with patch.object(sender, "_open_https", side_effect=[
            self.response({"access_token": "fake"}), self.response({"id": ""}),
        ]):
            with self.assertRaises(sender.DeliveryError):
                sender.send_report("duvida", environ=self.env, base_dir=self.root)

    def test_file_exception_is_sanitized_before_network(self):
        with patch.object(sender, "_open_https") as transport:
            with self.assertRaisesRegex(sender.DeliveryError, "Não foi possível ler o relatório"):
                sender.send_report("duvida", environ=self.env, base_dir=self.root)
            transport.assert_not_called()

    def test_unknown_type_fails_before_network(self):
        with patch.object(sender, "_open_https") as transport:
            with self.assertRaisesRegex(ValueError, "Tipo de relatório inválido"):
                sender.send_report("desconhecido", environ=self.env, base_dir=self.root)
            transport.assert_not_called()


if __name__ == "__main__":
    unittest.main()
