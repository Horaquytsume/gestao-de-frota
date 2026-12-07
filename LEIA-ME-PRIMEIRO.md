# Assistente automático — opção gratuita em preparação

Esta versão está em um PR rascunho para revisão. Não integre à `main` nem configure segredos até decidir se quer ativá-la. Nenhuma integração real foi testada.

## IA gratuita
- A IA usa `openrouter/free` na API do OpenRouter e solicita limite de preço zero para entrada, saída e requisição. Não há lista de alternativas pagas. Confira as condições e limites atuais em https://openrouter.ai/docs/cookbook/get-started/free-models-router-playground. A disponibilidade e as cotas podem mudar; se indisponível ou limitada, a chamada falha. O limite ainda não foi verificado com uma conta real.
- Para usar posteriormente, será preciso criar uma conta e uma chave no OpenRouter e cadastrar `OPENROUTER_API_KEY` em Settings > Secrets and variables > Actions > New repository secret. Não coloque a chave em código nem em mensagens. Verifique também limites de gastos e a configuração da conta. Os testes simulados não precisam de chave.
- O título e parte do texto das questões, ou até 70 mil caracteres de arquivos de código elegíveis, são enviados ao OpenRouter e aos provedores dos modelos. Confira suas políticas de privacidade e retenção; não envie dados sensíveis. O roteador pode escolher modelos diferentes, com qualidade variável.

## Antes de qualquer ativação
- **Atenção:** se este PR for integrado e o workflow de dúvidas estiver habilitado e configurado, novas issues de usuários não identificados como bots podem receber respostas públicas sem aprovação prévia. O conteúdo de terceiros pode influenciar a IA. Não responde comentários posteriores. Decida explicitamente se quer esse comportamento.
- A revisão está programada para segundas às 09:30 UTC e também pode ser executada manualmente; gera um artefato por até 90 dias, sem executar testes ou alterar o projeto. Visitas são consultadas diariamente às 09:15 UTC, e o relatório também fica em artefato por até 90 dias. Agendamentos podem atrasar.
- Para visitas, será necessário um token granular limitado ao repositório, com permissão Administration: Read-only, cadastrado como `TRAFFIC_TOKEN`. Nunca o compartilhe em mensagens ou código. Dados de visitantes únicos por dia não devem ser somados para obter visitantes únicos no período.
- Verifique as permissões, limites, privacidade, custos eventualmente associados ao GitHub e os comportamentos automáticos antes de integrar. Teste primeiro apenas com dados fictícios e revisão humana. Não confunda testes simulados com integração real.

## Testes locais sem rede
Execute `python -m unittest discover -s .github/assistente -p 'test_*.py'`. As chamadas são simuladas; os testes não validam conta, cotas, provedor ou Actions reais.
