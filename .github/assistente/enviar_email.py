"""Envio privado dos relatórios do assistente via Gmail SMTP.

Não responde a issues nem publica comentários. O destinatário é sempre o
endereço autenticado configurado em GMAIL_USUARIO.
"""
from __future__ import annotations

import os
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path
from typing import Mapping, Sequence

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
SMTP_TIMEOUT = 15
BASE_DIR = Path(__file__).resolve().parents[2]

REPORTS = {
    "duvida": ("resposta-issue.md", "Atualizacao privada"),
    "revisao": ("revisao-codigo.md", "Revisao privada"),
    "visitas": ("relatorio-visitas.json", "Relatorio privado"),
}

# Restrito a endereços simples ASCII: impede que configuração acidental ou
# maliciosa injete outros destinatários/cabeçalhos.
_EMAIL_RE = re.compile(
    r"\A[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,}\Z"
)


class DeliveryError(Exception):
    """Erro de envio com mensagem segura para exibição no terminal."""


def _credentials(environ: Mapping[str, str]) -> tuple[str, str]:
    user = environ.get("GMAIL_USUARIO", "")
    password = environ.get("GMAIL_SENHA_APP", "")
    if not user or not password:
        raise DeliveryError("Credenciais Gmail ausentes.")
    if not _EMAIL_RE.fullmatch(user):
        raise DeliveryError("GMAIL_USUARIO inválido.")
    return user, password


def send_report(
    report_type: str,
    *,
    environ: Mapping[str, str] | None = None,
    smtp_factory=None,
    base_dir: Path | None = None,
) -> None:
    """Envia o arquivo do tipo selecionado somente ao usuário autenticado."""
    if report_type not in REPORTS:
        raise ValueError("Tipo de relatório inválido.")

    env = os.environ if environ is None else environ
    # Validar segredos antes de abrir qualquer conexão de rede.
    sender, password = _credentials(env)
    filename, subject = REPORTS[report_type]
    root = BASE_DIR if base_dir is None else Path(base_dir)
    try:
        body = (root / filename).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise DeliveryError("Não foi possível ler o relatório.") from None

    message = EmailMessage()
    message["From"] = sender
    message["To"] = sender
    message["Subject"] = subject
    message.set_content(body)

    factory = smtplib.SMTP_SSL if smtp_factory is None else smtp_factory
    try:
        with factory(
            SMTP_HOST,
            SMTP_PORT,
            context=ssl.create_default_context(),
            timeout=SMTP_TIMEOUT,
        ) as server:
            server.login(sender, password)
            # Destinatário explícito, independente de qualquer conteúdo do arquivo.
            server.send_message(message, from_addr=sender, to_addrs=[sender])
    except Exception:
        # A exceção original pode conter endereço, resposta SMTP ou dados sensíveis.
        raise DeliveryError("Falha segura no envio do relatório.") from None


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or args[0] not in REPORTS:
        print(
            "Uso: python .github/assistente/enviar_email.py {duvida,revisao,visitas}",
            file=sys.stderr,
        )
        return 2
    try:
        send_report(args[0])
    except (DeliveryError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("Relatório enviado privadamente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
