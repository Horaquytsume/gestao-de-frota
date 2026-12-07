import json, os, urllib.request, urllib.error

def request_json(url, token, payload=None):
    if not token:
        raise RuntimeError('Credencial necessária não configurada no GitHub Actions.')
    body = None if payload is None else json.dumps(payload).encode('utf-8')
    headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/json', 'Content-Type': 'application/json', 'User-Agent': 'assistente-gestao-frota'}
    req = urllib.request.Request(url, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        # HTTPError também é um response/stream: feche o corpo para liberar
        # a conexão mesmo quando a API responde com erro.
        exc.close()
        raise RuntimeError('Falha na API: HTTP ' + str(exc.code)) from None

def perguntar(instrucoes, entrada):
    # Somente o roteador gratuito. Nenhum modelo pago é usado como alternativa.
    data = request_json('https://openrouter.ai/api/v1/responses', os.environ.get('OPENROUTER_API_KEY'), {
        'model': 'openrouter/free', 'instructions': instrucoes, 'input': entrada,
        'max_output_tokens': 1500,
        'provider': {'max_price': {'prompt': 0, 'completion': 0, 'request': 0}},
    })
    if data.get('status') != 'completed':
        raise RuntimeError('Resposta da IA incompleta ou indisponível: ' + str(data.get('status')))
    textos = [c.get('text','') for item in data.get('output',[]) if item.get('type') == 'message' for c in item.get('content',[]) if c.get('type') == 'output_text']
    resposta = '\n'.join(textos).strip()
    if not resposta:
        raise RuntimeError('A IA não retornou texto; nada será publicado.')
    return resposta
