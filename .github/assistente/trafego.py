import os, json, datetime
from comum import request_json
repo = os.environ['GITHUB_REPOSITORY']
dados = request_json('https://api.github.com/repos/' + repo + '/traffic/views?per=day', os.environ.get('TRAFFIC_TOKEN'))
resultado = {'repositorio': repo, 'consultado_em_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'periodo': 'últimos 14 dias disponíveis', 'visualizacoes': dados['count'], 'visitantes_unicos_no_periodo': dados['uniques'], 'dias': dados['views']}
with open('relatorio-visitas.json','w',encoding='utf-8') as f:
    json.dump(resultado, f, ensure_ascii=False, indent=2)
print('Visualizações:', dados['count'], '| Visitantes únicos no período:', dados['uniques'])
