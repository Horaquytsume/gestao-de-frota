"""Envio privado de relatórios pela Gmail API com OAuth 2.0.

O destinatário é configurado fora do repositório; nunca é derivado de issues
ou de conteúdo produzido pelo modelo. Este módulo não publica respostas.
"""
from __future__ import annotations

import base64
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request
from email.message import EmailMessage
from pathlib import Path
from typing import Mapping, Sequence

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
HTTP_TIMEOUT = 15
MAX_RESPONSE_BYTES = 1_000_000
BASE_DIR = Path(__file__).resolve().parents[2]

REPORTS = {
    "duvida": ("resposta-issue.md", "Atualizacao privada"),
    "revisao": ("revisao-codigo.md", "Revisao privada"),
    "visitas": ("relatorio-visitas.json", "Relatorio privado"),
}

# Endereço ASCII simples; rejeita CR/LF e construções de cabeçalho/destinatário.
_EMAIL_RE = re.compile(
    r"\A[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,}\Z"
)


class DeliveryError(Exception):
    """Erro de envio com mensagem segura para exibição no terminal."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Não encaminha requisições/token Bearer a um destino de redirect."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_https(request: urllib.request.Request, timeout: int):
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
        _NoRedirect(),
    )
    return opener.open(request, timeout=timeout)


def _credentials(environ: Mapping[str, str]) -> tuple[str, str, str, str]:
    client_id = environ.get("GMAIL_CLIENT_ID", "")
    client_secret = environ.get("GMAIL_CLIENT_SECRET", "")
    refresh_token = environ.get("GMAIL_REFRESH_TOKEN", "")
    recipient = environ.get("GMAIL_RECIPIENT", "")
    if not all((client_id, client_secret, refresh_token, recipient)):
        raise DeliveryError("Configuração Gmail incompleta.")
    if not _EMAIL_RE.fullmatch(recipient):
        raise DeliveryError("Destinatário Gmail inválido.")
    return client_id, client_secret, refresh_token, recipient


def _post_json(url: str, payload: bytes, headers: Mapping[str, str]) -> Mapping[str, object]:
    request = urllib.request.Request(url, data=payload, headers=dict(headers), method="POST")
    with _open_https(request, HTTP_TIMEOUT) as response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise DeliveryError("Resposta do serviço inválida.")
    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise DeliveryError("Resposta do serviço inválida.")
    return parsed


def _access_token(client_id: str, client_secret: str, refresh_token: str) -> str:
    form = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("ascii")
    result = _post_json(
        TOKEN_URL,
        form,
        {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
    )
    # Google pode retornar scope; se o fizer, exija exatamente a permissão mínima.
    # Se ausente, não se presume qual escopo foi concedido: isso deve ser conferido
    # no consentimento OAuth e no cadastro do cliente.
    if "scope" in result:
        returned_scopes = result["scope"]
        if not isinstance(returned_scopes, str) or set(returned_scopes.split()) != {SEND_SCOPE}:
            raise DeliveryError("Escopos OAuth inesperados.")
    token = result.get("access_token")
    if not isinstance(token, str) or not token or result.get("token_type", "Bearer").lower() != "bearer":
        raise DeliveryError("Resposta OAuth inválida.")
    return token


def send_report(
    report_type: str,
    *,
    environ: Mapping[str, str] | None = None,
    base_dir: Path | None = None,
) -> None:
    """Envia um relatório selecionado somente ao endereço configurado."""
    if report_type not in REPORTS:
        raise ValueError("Tipo de relatório inválido.")

    env = os.environ if environ is None else environ
    # Validar configuração e ler o arquivo antes de abrir qualquer conexão.
    client_id, client_secret, refresh_token, recipient = _credentials(env)
    filename, subject = REPORTS[report_type]
    root = BASE_DIR if base_dir is None else Path(base_dir)
    try:
        body = (root / filename).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise DeliveryError("Não foi possível ler o relatório.") from None

    message = EmailMessage()
    message["From"] = recipient
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")

    try:
        token = _access_token(client_id, client_secret, refresh_token)
        payload = json.dumps({"raw": raw_message}, separators=(",", ":")).encode("utf-8")
        result = _post_json(
            SEND_URL,
            payload,
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"},
        )
        if not isinstance(result.get("id"), str) or not result["id"]:
            raise DeliveryError("Resposta de envio inválida.")
    except Exception:
        # Nunca propagar erros HTTP/JSON: podem incluir tokens, corpo ou dados privados.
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
