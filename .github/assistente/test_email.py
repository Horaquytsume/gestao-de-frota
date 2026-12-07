"""Testes unitários locais: nenhuma conexão SMTP nem credencial real."""
import ssl
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import Mock, patch

import enviar_email as sender


class SendReportTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.user = "owner@example.test"
        self.env = {"GMAIL_USUARIO": self.user, "GMAIL_SENHA_APP": "fake-test-secret"}

    def write_report(self, filename, body="Relatório de teste"):
        (self.root / filename).write_text(body, encoding="utf-8")

    def make_smtp(self):
        server = Mock()
        context_manager = Mock()
        context_manager.__enter__ = Mock(return_value=server)
        context_manager.__exit__ = Mock(return_value=False)
        factory = Mock(return_value=context_manager)
        return factory, server

    def test_success_uses_verified_ssl_and_sends_to_own_address_only(self):
        # Texto que parece cabeçalho/destinatário continua sendo apenas conteúdo.
        hostile_body = "Resumo\nTo: attacker@example.invalid\nBcc: attacker@example.invalid\n\nTexto"
        self.write_report("resposta-issue.md", hostile_body)
        factory, server = self.make_smtp()

        sender.send_report("duvida", environ=self.env, smtp_factory=factory, base_dir=self.root)

        factory.assert_called_once()
        args, kwargs = factory.call_args
        self.assertEqual(args, ("smtp.gmail.com", 465))
        self.assertEqual(kwargs["timeout"], sender.SMTP_TIMEOUT)
        self.assertIsInstance(kwargs["context"], ssl.SSLContext)
        self.assertTrue(kwargs["context"].check_hostname)
        self.assertEqual(kwargs["context"].verify_mode, ssl.CERT_REQUIRED)
        server.login.assert_called_once_with(self.user, "fake-test-secret")
        message, = server.send_message.call_args.args
        self.assertIsInstance(message, EmailMessage)
        self.assertEqual(message["To"], self.user)
        self.assertEqual(message["From"], self.user)
        self.assertEqual(message["Subject"], "Atualizacao privada")
        self.assertEqual(message.get_content(), hostile_body + "\n")
        server.send_message.assert_called_once_with(
            message, from_addr=self.user, to_addrs=[self.user]
        )

    def test_each_type_maps_to_fixed_artifact_and_innocuous_subject(self):
        expected = {
            "revisao": ("revisao-codigo.md", "Revisao privada"),
            "visitas": ("relatorio-visitas.json", "Relatorio privado"),
        }
        for report_type, (filename, subject) in expected.items():
            with self.subTest(report_type=report_type):
                self.write_report(filename, "conteudo")
                factory, server = self.make_smtp()
                sender.send_report(
                    report_type, environ=self.env, smtp_factory=factory, base_dir=self.root
                )
                sent_message = server.send_message.call_args.args[0]
                self.assertEqual(sent_message["Subject"], subject)
                self.assertEqual(sent_message.get_content(), "conteudo\n")
                self.assertEqual(server.send_message.call_args.kwargs["to_addrs"], [self.user])

    def test_smtp_exception_is_sanitized(self):
        self.write_report("revisao-codigo.md")
        factory, server = self.make_smtp()
        server.login.side_effect = RuntimeError("private-address-and-secret-detail")

        with self.assertRaises(sender.DeliveryError) as caught:
            sender.send_report("revisao", environ=self.env, smtp_factory=factory, base_dir=self.root)

        self.assertEqual(str(caught.exception), "Falha segura no envio do relatório.")
        self.assertNotIn("private-address-and-secret-detail", str(caught.exception))

    def test_file_exception_is_sanitized(self):
        factory, _ = self.make_smtp()
        with self.assertRaisesRegex(sender.DeliveryError, "Não foi possível ler o relatório"):
            sender.send_report("duvida", environ=self.env, smtp_factory=factory, base_dir=self.root)
        factory.assert_not_called()

    def test_unknown_type_fails_before_network(self):
        factory, _ = self.make_smtp()
        with self.assertRaisesRegex(ValueError, "Tipo de relatório inválido"):
            sender.send_report("desconhecido", environ=self.env, smtp_factory=factory, base_dir=self.root)
        factory.assert_not_called()

    def test_missing_each_secret_fails_before_network(self):
        factory, _ = self.make_smtp()
        for env in (
            {"GMAIL_SENHA_APP": "fake-test-secret"},
            {"GMAIL_USUARIO": self.user},
            {},
        ):
            with self.subTest(env=tuple(env)):
                with self.assertRaisesRegex(sender.DeliveryError, "Credenciais Gmail ausentes"):
                    sender.send_report("duvida", environ=env, smtp_factory=factory, base_dir=self.root)
        factory.assert_not_called()

    def test_invalid_injected_address_fails_before_network(self):
        factory, _ = self.make_smtp()
        invalid_env = {"GMAIL_USUARIO": "owner@example.test\r\nBcc:bad@invalid.test",
                       "GMAIL_SENHA_APP": "fake-test-secret"}
        with self.assertRaisesRegex(sender.DeliveryError, "GMAIL_USUARIO inválido"):
            sender.send_report("duvida", environ=invalid_env, smtp_factory=factory, base_dir=self.root)
        factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
