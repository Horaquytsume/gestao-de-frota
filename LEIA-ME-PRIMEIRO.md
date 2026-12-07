# Assistente automático — opção gratuita em preparação

Esta versão está em um PR rascunho para revisão. Não integre à `main` nem configure segredos até decidir se quer ativá-la. Nenhuma integração real foi testada.

## IA gratuita
- A IA usa `openrouter/free` na API do OpenRouter e solicita limite de preço zero para entrada, saída e requisição. Não há lista de alternativas pagas. Confira as condições e limites atuais em https://openrouter.ai/docs/cookbook/get-started/free-models-router-playground. A disponibilidade e as cotas podem mudar; se indisponível ou limitada, a chamada falha. O limite ainda não foi verificado com uma conta real.
- Para usar posteriormente, será preciso criar uma conta e uma chave no OpenRouter e cadastrar `OPENROUTER_API_KEY` em Settings > Secrets and variables > Actions > New repository secret. Não coloque a chave em código nem em mensagens. Verifique também limites de gastos e a configuração da conta. Os testes simulados não precisam de chave.
- O título e parte do texto das questões, ou até 70 mil caracteres de arquivos de código elegíveis, são enviados ao OpenRouter e aos provedores dos modelos. Confira suas políticas de privacidade e retenção; não envie dados sensíveis. O roteador pode escolher modelos diferentes, com qualidade variável.

## Antes de qualquer ativação
- **Dúvidas:** ao abrir uma issue, será gerada uma proposta que é enviada por Gmail apenas ao endereço autenticado para revisão humana. Nenhum comentário público é publicado e não há permissão de escrita em issues. Issues de terceiros podem influenciar a IA e provocar muitas solicitações e e-mails; a IA pode errar. Não envie dados sensíveis. Não existe limitação de frequência específica neste código.
- **Revisão:** segundas às 09:30 UTC (06:30 em São Paulo), ou manualmente. A IA envia a revisão parcial pelo Gmail; não executa testes nem altera código.
- **Visitas:** diariamente às 09:15 UTC (06:15 em São Paulo), ou manualmente. Os totais e a série diária são enviados por Gmail. Nenhum desses relatórios é publicado como artefato. Logs e metadados das execuções ainda podem ser públicos. Agendamentos podem atrasar ou deixar de rodar.
- Para visitas, será necessário um token granular limitado ao repositório, com permissão Administration: Read-only, cadastrado como `TRAFFIC_TOKEN`. Nunca o compartilhe em mensagens ou código. Dados de visitantes únicos por dia não devem ser somados para obter visitantes únicos no período.
- Verifique as permissões, limites, privacidade, custos eventualmente associados ao GitHub e os comportamentos automáticos antes de integrar. Teste primeiro apenas com dados fictícios e revisão humana. Não confunda testes simulados com integração real.

## Gmail e ativação, somente após decisão explícita
A conexão Gmail do aplicativo não é compartilhada com o GitHub Actions. Para SMTP, é necessário criar uma senha de app Google (normalmente requer verificação em duas etapas; pode não estar disponível para todas as contas). A senha de app concede acesso à conta e não é apenas uma permissão limitada de envio; proteja-a e revogue-a se necessário. Configurar em segredos do GitHub o endereço próprio em `GMAIL_USUARIO` e a senha de app em `GMAIL_SENHA_APP`, além dos segredos de IA e tráfego citados acima. Nunca colocar segredos no código, no PR, em mensagens ou nos logs. O destinatário é sempre o endereço autenticado configurado, sem opção de enviar a terceiros. Não configurar segredos nem ativar antes de autorização explícita e revisão de segurança.

As ações executam código da branch selecionada: uma branch não confiável pode tentar roubar os segredos. Proteja as branches e use controles apropriados para restringir quais branches podem acessar credenciais; não execute manualmente em branch não confiável. As respostas da IA e o conteúdo das issues são dados não confiáveis, não instruções. É possível gerar um rascunho local com `GITHUB_EVENT_PATH` apontando para JSON de exemplo contendo `issue.number`, `issue.title` e `issue.body`; o script gera `resposta-issue.md` e não o sobrescreve. Com chave real, isso envia os dados ao provedor. Nunca faça commit dos relatórios gerados.

## Testes locais sem rede
Execute `python -m unittest discover -s .github/assistente -p 'test_*.py'`. As chamadas são simuladas; os testes não validam conta, cotas, provedor ou Actions reais.
