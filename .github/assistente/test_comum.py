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
            evento.write_text(json.dumps({'inputs': {'issue_number': '8'}}), encoding='utf-8')
            with patch.dict(os.environ, {'GITHUB_EVENT_PATH': str(evento), 'GITHUB_REPOSITORY': 'exemplo/frota', 'GH_TOKEN': 'ficticio'}), patch.object(comum, 'perguntar', side_effect=RuntimeError('falha simulada')), patch.object(comum, 'request_json', return_value={'number': 8, 'state': 'open', 'title': 'Teste', 'body': 'Fictício'}):
                with self.assertRaises(RuntimeError):
                    runpy.run_path(str(ROOT / 'ajuda.py'), run_name='__main__')


    def test_rascunho_local_sem_github_e_sem_sobrescrever(self):
        with tempfile.TemporaryDirectory() as d:
            pasta = pathlib.Path(d)
            evento = pasta / 'evento.json'
            evento.write_text(json.dumps({'inputs': {'issue_number': '8'}}), encoding='utf-8')
            anterior = os.getcwd()
            try:
                os.chdir(pasta)
                with patch.dict(os.environ, {'GITHUB_EVENT_PATH': str(evento), 'GITHUB_REPOSITORY': 'exemplo/frota', 'GH_TOKEN': 'token-ficticio'}, clear=True), patch.object(comum, 'perguntar', return_value='Resposta fictícia'), patch.object(comum, 'request_json', return_value={'number': 8, 'state': 'open', 'title': 'Teste', 'body': 'Fictício'}):
                    runpy.run_path(str(ROOT / 'ajuda.py'), run_name='__main__')
                    rascunho = pasta / 'resposta-issue.md'
                    self.assertIn('https://github.com/exemplo/frota/issues/8', rascunho.read_text(encoding='utf-8'))
                    self.assertIn('Resposta fictícia', rascunho.read_text(encoding='utf-8'))
                    with self.assertRaises(FileExistsError):
                        runpy.run_path(str(ROOT / 'ajuda.py'), run_name='__main__')
                    self.assertIn('Resposta fictícia', rascunho.read_text(encoding='utf-8'))
            finally:
                os.chdir(anterior)

    def test_workflows_nao_disparam_publicamente_nem_por_agenda(self):
        fluxos = list((ROOT.parent / 'workflows').glob('assistente-*.yml'))
        self.assertEqual(len(fluxos), 3)
        for caminho in fluxos:
            with self.subTest(fluxo=caminho.name):
                fluxo = caminho.read_text(encoding='utf-8')
                self.assertIn('workflow_dispatch:', fluxo)
                self.assertNotIn('schedule:', fluxo)
                self.assertNotIn('\n  issues:\n', fluxo)
                self.assertIn("github.actor == 'Horaquytsume'", fluxo)
                self.assertIn('cancel-in-progress: false', fluxo)
                self.assertNotIn('>/dev/null', fluxo)
                self.assertNotIn('issues: write', fluxo)
                self.assertIn('persist-credentials: false', fluxo)
        ajuda = (ROOT.parent / 'workflows' / 'assistente-ajuda.yml').read_text(encoding='utf-8')
        self.assertIn('issues: read', ajuda)
        self.assertIn('GH_TOKEN: ${{ github.token }}', ajuda)
        self.assertIn('issue_number:', ajuda)
        self.assertIn('enviar_email.py duvida', ajuda)
        self.assertNotIn('upload-artifact', ajuda)

    def test_issue_fetch_rejeita_input_invalido_fechada_e_pr(self):
        from ajuda import carregar_issue
        with patch.object(comum, 'request_json') as api:
            with self.assertRaises(RuntimeError):
                carregar_issue({'inputs': {'issue_number': '1/../2'}}, 'exemplo/frota', 'ficticio')
            api.assert_not_called()
        for issue in (
            {'number': 8, 'state': 'closed', 'title': 'x', 'body': ''},
            {'number': 8, 'state': 'open', 'pull_request': {'url': 'x'}, 'title': 'x', 'body': ''},
        ):
            with self.subTest(issue=issue), patch.object(comum, 'request_json', return_value=issue):
                with self.assertRaises(RuntimeError):
                    carregar_issue({'inputs': {'issue_number': '8'}}, 'exemplo/frota', 'ficticio')

    def test_timeout_ou_json_invalido_falham_sem_nova_chamada(self):
        for erro in (TimeoutError('simulado'), json.JSONDecodeError('invalido', '', 0)):
            with self.subTest(erro=type(erro).__name__), patch('urllib.request.urlopen', side_effect=erro) as rede:
                with self.assertRaises(type(erro)):
                    comum.request_json('https://openrouter.ai/api/v1/responses', 'ficticio', {})
                self.assertEqual(rede.call_count, 1)

if __name__ == '__main__':
    unittest.main()
