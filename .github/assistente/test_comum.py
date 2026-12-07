import io
import json
import os
import pathlib
import runpy
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import comum

ROOT = pathlib.Path(__file__).parent

class TestOpenRouterGratuito(unittest.TestCase):
    def test_configuracao_gratuita(self):
        resultado = {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': ' Olá '}]}]}
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'chave-ficticia'}), patch.object(comum, 'request_json', return_value=resultado) as api:
            self.assertEqual(comum.perguntar('instrução', 'entrada'), 'Olá')
        url, token, payload = api.call_args.args
        self.assertEqual(url, 'https://openrouter.ai/api/v1/responses')
        self.assertEqual(token, 'chave-ficticia')
        self.assertEqual(payload['model'], 'openrouter/free')
        self.assertEqual(payload['provider']['max_price'], {'prompt': 0, 'completion': 0, 'request': 0})
        self.assertNotIn('models', payload)
        self.assertNotIn('plugins', payload)
        self.assertEqual(payload['max_output_tokens'], 1500)

    def test_sem_chave_nao_usa_rede(self):
        with patch.dict(os.environ, {}, clear=True), patch('urllib.request.urlopen') as rede:
            with self.assertRaises(RuntimeError):
                comum.perguntar('instrução', 'entrada')
            rede.assert_not_called()

    def test_resposta_incompleta_ou_vazia_falha(self):
        for resposta in ({'status': 'incomplete'}, {'status': 'failed'}, {}, {'status':'completed', 'output': []}, {'status':'completed', 'output':[{'type':'message', 'content':[{'type':'output_text', 'text':'  '}]}]}):
            with self.subTest(resposta=resposta), patch.object(comum, 'request_json', return_value=resposta):
                with self.assertRaises(RuntimeError):
                    comum.perguntar('instrução', 'entrada')

    def test_erros_http_nao_retentam_nem_divulgam_corpo(self):
        for status in (400, 401, 402, 403, 404, 429, 500, 502):
            erro = urllib.error.HTTPError('https://openrouter.ai', status, 'detalhes sensíveis', {}, io.BytesIO(b'segredo ficticio'))
            with self.subTest(status=status), patch('urllib.request.urlopen', side_effect=erro) as rede:
                with self.assertRaises(RuntimeError) as exc:
                    comum.request_json('https://openrouter.ai/api/v1/responses', 'ficticio', {})
                self.assertEqual(str(exc.exception), f'Falha na API: HTTP {status}')
                self.assertEqual(rede.call_count, 1)

    def test_quando_ia_falha_nao_publica(self):
        with tempfile.TemporaryDirectory() as d:
            evento = pathlib.Path(d) / 'evento.json'
            evento.write_text(json.dumps({'issue': {'number': 8, 'title': 'Teste', 'body': 'Fictício'}}), encoding='utf-8')
            with patch.dict(os.environ, {'GITHUB_EVENT_PATH': str(evento), 'GITHUB_REPOSITORY': 'exemplo/frota', 'GH_TOKEN': 'ficticio'}), patch.object(comum, 'perguntar', side_effect=RuntimeError('falha simulada')), patch.object(comum, 'request_json') as publicar:
                with self.assertRaises(RuntimeError):
                    runpy.run_path(str(ROOT / 'ajuda.py'))
                publicar.assert_not_called()

    def test_rascunho_local_sem_github_e_sem_sobrescrever(self):
        with tempfile.TemporaryDirectory() as d:
            pasta = pathlib.Path(d)
            evento = pasta / 'evento.json'
            evento.write_text(json.dumps({'issue': {'number': 8, 'title': 'Teste', 'body': 'Fictício'}}), encoding='utf-8')
            anterior = os.getcwd()
            try:
                os.chdir(pasta)
                with patch.dict(os.environ, {'GITHUB_EVENT_PATH': str(evento), 'GITHUB_REPOSITORY': 'exemplo/frota'}, clear=True), patch.object(comum, 'perguntar', return_value='Resposta fictícia'), patch('urllib.request.urlopen', side_effect=AssertionError('Rede proibida')):
                    runpy.run_path(str(ROOT / 'ajuda.py'))
                    rascunho = pasta / 'resposta-issue.md'
                    self.assertIn('https://github.com/exemplo/frota/issues/8', rascunho.read_text(encoding='utf-8'))
                    self.assertIn('Resposta fictícia', rascunho.read_text(encoding='utf-8'))
                    with self.assertRaises(FileExistsError):
                        runpy.run_path(str(ROOT / 'ajuda.py'))
                    self.assertIn('Resposta fictícia', rascunho.read_text(encoding='utf-8'))
            finally:
                os.chdir(anterior)

    def test_workflow_envia_proposta_sem_publicacao(self):
        fluxo = (ROOT.parent / 'workflows' / 'assistente-ajuda.yml').read_text(encoding='utf-8')
        self.assertNotIn('issues: write', fluxo)
        self.assertNotIn('GH_TOKEN', fluxo)
        self.assertNotIn('upload-artifact', fluxo)
        self.assertIn('types: [opened]', fluxo)
        self.assertIn('enviar_email.py duvida', fluxo)
        self.assertIn('persist-credentials: false', fluxo)

    def test_timeout_ou_json_invalido_falham_sem_nova_chamada(self):
        for erro in (TimeoutError('simulado'), json.JSONDecodeError('invalido', '', 0)):
            with self.subTest(erro=type(erro).__name__), patch('urllib.request.urlopen', side_effect=erro) as rede:
                with self.assertRaises(type(erro)):
                    comum.request_json('https://openrouter.ai/api/v1/responses', 'ficticio', {})
                self.assertEqual(rede.call_count, 1)

if __name__ == '__main__':
    unittest.main()
