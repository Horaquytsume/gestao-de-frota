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
        raise RuntimeError('Falha na API: HTTP ' + str(exc.code)) from None

def perguntar(instrucoes, entrada):
    modelo = os.environ.get('OPENAI_MODEL') or 'gpt-4.1-mini'
    data = request_json('https://api.openai.com/v1/responses', os.environ.get('OPENAI_API_KEY'), {'model': modelo, 'instructions': instrucoes, 'input': entrada, 'max_output_tokens': 1500, 'store': False})
    if data.get('status') != 'completed':
        raise RuntimeError('Resposta da IA incompleta ou indisponível: ' + str(data.get('status')))
    textos = [c.get('text','') for item in data.get('output',[]) if item.get('type') == 'message' for c in item.get('content',[]) if c.get('type') == 'output_text']
    resposta = '\n'.join(textos).strip()
    if not resposta:
        raise RuntimeError('A IA não retornou texto; nada será publicado.')
    return resposta
