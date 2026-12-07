# Assistente automático — opção gratuita em preparação

Esta versão está em um PR rascunho para revisão. Não integre à `main` nem configure segredos até decidir se quer ativá-la. Nenhuma integração real foi testada; o envio Gmail descrito abaixo foi exercitado apenas com transporte simulado.

## IA gratuita
- A IA usa `openrouter/free` na API do OpenRouter e solicita limite de preço zero para entrada, saída e requisição. Não há lista de alternativas pagas. Confira as condições e limites atuais em https://openrouter.ai/docs/cookbook/get-started/free-models-router-playground. A disponibilidade e as cotas podem mudar; se indisponível ou limitada, a chamada falha. O limite ainda não foi verificado com uma conta real.
- Para usar posteriormente, será preciso criar uma conta e uma chave no OpenRouter e cadastrar `OPENROUTER_API_KEY` em Settings > Secrets and variables > Actions > New repository secret. Não coloque a chave em código nem em mensagens. Verifique também limites de gastos e a configuração da conta. Os testes simulados não precisam de chave.
- O título e parte do texto das questões, ou até 70 mil caracteres de arquivos de código elegíveis, são enviados ao OpenRouter e aos provedores dos modelos. Confira suas políticas de privacidade e retenção; não envie dados sensíveis. O roteador pode escolher modelos diferentes, com qualidade variável.

## Antes de qualquer ativação
- **Dúvidas:** o fluxo foi limitado à execução manual pelo proprietário do repositório, informando o número de uma issue aberta. Abrir issue não dispara a IA nem envia e-mail; o workflow tem somente leitura de issues e não publica comentários. A execução manual gera uma proposta e a envia por Gmail ao endereço fixo. O bloqueio de concorrência reduz execuções simultâneas para a mesma issue, mas ainda não há registro persistente de issue já enviada: repetir uma execução pode gerar e-mail duplicado. Não ativar até escolher e testar um mecanismo durável de idempotência. Conteúdo de issue pública é enviado ao OpenRouter; não inclua dados sensíveis.
- **Revisão:** somente manual, pelo proprietário do repositório. A IA envia uma revisão parcial pelo Gmail para revisão humana; não executa testes nem altera código. Trate cada conclusão como sugestão, confira-a contra o código e testes, e não aplique automaticamente.
- **Visitas:** somente manual, pelo proprietário do repositório. Os totais e a série diária são enviados por Gmail. Nenhum desses relatórios é publicado como artefato. Logs e metadados das execuções ainda podem ser públicos. Agendamentos podem atrasar ou deixar de rodar.
- Para visitas, será necessário um token granular limitado ao repositório, com permissão Administration: Read-only, cadastrado como `TRAFFIC_TOKEN`. Nunca o compartilhe em mensagens ou código. Dados de visitantes únicos por dia não devem ser somados para obter visitantes únicos no período.
- Verifique as permissões, limites, privacidade, custos eventualmente associados ao GitHub e os comportamentos automáticos antes de integrar. Teste primeiro apenas com dados fictícios e revisão humana. Não confunda testes simulados com integração real.

## Gmail API OAuth 2 — configuração futura, somente após decisão explícita

O envio foi alterado de SMTP para Gmail API com OAuth 2.0. O código troca um refresh token por um access token e chama apenas `users/me/messages/send`. O único escopo solicitado/contemplado é `https://www.googleapis.com/auth/gmail.send` (envio em nome do usuário); não use `gmail.modify`, `gmail.readonly` nem `https://mail.google.com/`. Se a resposta do endpoint OAuth trouxer `scope`, o código rejeita escopos diferentes ou adicionais; se não trouxer, isso **não** prova o escopo concedido. Confira o escopo exato no consentimento e na configuração da concessão OAuth.

O endereço de destino é o valor fixo externo `GMAIL_RECIPIENT`, nunca derivado do texto da issue, relatório ou modelo. O cabeçalho From também usa esse endereço. O escopo gmail.send não permite ao programa consultar e confirmar qual conta foi autorizada; não presuma nem afirme que o endereço é a identidade da conta OAuth. Configure e conceda o acesso usando a conta que deve enviar; Gmail poderá rejeitar o From se não for um endereço autorizado para essa conta. Não há descoberta da conta nem validação real de identidade no código.

### Preparar projeto e consentimento no Google Cloud
1. Crie ou escolha um projeto no Google Cloud Console e habilite **Gmail API** (APIs & Services > Library). Use um projeto dedicado a esta automação.
2. Configure a tela de consentimento OAuth (Google Auth Platform/ APIs & Services > OAuth consent screen). Informe apenas dados verdadeiros e necessários. Para uso em teste, deixe o app em **Testing** e adicione somente a conta Google que fará a autorização como test user. A tela de consentimento precisa declarar o escopo exato `https://www.googleapis.com/auth/gmail.send`; remova escopos desnecessários.
3. Em Credentials, crie um OAuth client ID apropriado para um fluxo local/offline controlado (por exemplo, Desktop app quando a concessão for feita localmente). Não use callback/cliente de terceiros nem envie credenciais ou códigos a serviços externos. Faça a autorização uma única vez em um ambiente local confiável, pedindo acesso offline (`access_type=offline`) e somente o escopo gmail.send. Armazene o refresh token diretamente em local seguro. Não cole client secret, código de autorização, access token ou refresh token em chat, issue, PR, log ou terminal compartilhado; nunca os coloque neste repositório.
4. Em app externo com status **Testing**, refresh tokens para escopos Gmail expiram após **7 dias**; será necessário renovar a concessão e substituir o secret quando expirar. Publicar o app muda o ciclo de vida, mas pode exigir verificação e análise para escopos sensíveis. Uso pessoal/desenvolvimento pode eventualmente qualificar para exceção de verificação segundo as regras do Google, mas isso não é automático nem garantido; confirme os requisitos vigentes antes de mudar para produção. Não confunda “Production” com aprovação/verificação concedida.
5. Confira que a autorização concedeu somente gmail.send e que o refresh token é do cliente OAuth deste projeto. O código não usa token armazenado em arquivo e não solicita escopos adicionais.

Referências oficiais (as regras podem mudar):
- Escopos Gmail: https://developers.google.com/identity/protocols/oauth2/scopes
- OAuth 2.0 e ciclo de vida dos tokens: https://developers.google.com/identity/protocols/oauth2/
- Preparação/verificação de escopos sensíveis: https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification

### Segredos no GitHub (não configurar neste PR)
Se decidir ativar depois da revisão, cadastre **cada valor separadamente** em Settings > Secrets and variables > Actions > New repository secret:
- `GMAIL_CLIENT_ID` — Client ID do cliente OAuth do projeto.
- `GMAIL_CLIENT_SECRET` — Client Secret desse cliente OAuth.
- `GMAIL_REFRESH_TOKEN` — refresh token concedido com somente gmail.send.
- `GMAIL_RECIPIENT` — endereço fixo que receberá todos os relatórios. Use secret (ou variável protegida equivalente), nunca um valor de issue/modelo nem um endereço codificado no repositório.

Os workflows só passam esses valores ao passo de envio. Não cadastre/configure agora: este PR não cria credenciais nem habilita execução. Trate todos os quatro valores como secretos; rotacione/revogue a concessão se houver exposição. O código não imprime token nem conteúdo do relatório, usa HTTPS com verificação TLS, timeout e sem seguir redirects, e sanitiza exceções. Ainda assim, workflows em branch não confiável podem tentar exfiltrar secrets. Proteja branches/revisões e restrinja quais branches podem executar com secrets. O workflow de issues num repositório público pode ser acionado por terceiros e enviar repetidamente a caixa fixa; credenciais Gmail não são uma defesa contra abuso do gatilho.

As respostas da IA e o conteúdo das issues são dados não confiáveis, não instruções. É possível gerar um rascunho local com `GITHUB_EVENT_PATH` apontando para JSON de exemplo contendo `issue.number`, `issue.title` e `issue.body`; o script gera `resposta-issue.md` e não o sobrescreve. Com chave real, isso envia os dados ao provedor. Nunca faça commit dos relatórios gerados.

## Testes locais sem rede
Execute `python -m unittest discover -s .github/assistente -p 'test_*.py'`. Os testes simulam completamente as respostas OAuth/Gmail e não usam credenciais nem conexão de rede; não validam conta, concessão, cotas, provedor ou Actions reais.
