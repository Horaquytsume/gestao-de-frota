# Assistente automático — primeiro teste

Projeto destinado a Horaquytsume/gestao-de-frota. Ele não modifica o código do projeto automaticamente nem cria solicitações de alteração. Esta primeira etapa gera recomendações para revisão humana, responde novas questões automaticamente e registra visitas em relatórios. Nenhuma automação estará ativa até a instalação e configuração.

## Instalação
1. Descompacte o arquivo ZIP. Copie a pasta oculta `.github` e seu conteúdo para a raiz do repositório sem apagar arquivos já existentes. Confira previamente se algum caminho já existe e, se existir, não o substitua sem revisar.
2. Faça um commit dos arquivos no ramo principal `main`. No GitHub pela interface web, é possível criar cada arquivo usando Add file > Create new file e digitando o caminho completo (inclusive `.github/`); copie o conteúdo correspondente. São sete arquivos na pasta `.github`.
3. No repositório, vá em Settings > Secrets and variables > Actions > New repository secret. Crie `OPENAI_API_KEY` com sua chave pessoal da API OpenAI. A API tem cobrança própria e requer acesso ao modelo. Não envie a chave em mensagens ou código.
4. Crie um token pessoal granular do GitHub restrito ao repositório gestao-de-frota com permissão de repositório Administration: Read-only. Crie o segredo `TRAFFIC_TOKEN` com ele. Trate-o como senha, defina expiração e renove quando necessário.
5. Opcional: em Variables, defina `OPENAI_MODEL` com um modelo da API Responses disponível na sua conta. Se não definido, o código usa `gpt-4.1-mini`.
6. Na guia Actions, habilite os fluxos, se necessário. Em Assistente - visitas e Assistente - revisão do código, use Run workflow para testar. Abra cada execução e baixe seus relatórios na seção Artifacts.
7. Para testar respostas, abra uma nova questão de teste. Ela será pública e poderá gerar cobrança da API. As questões existentes não são respondidas automaticamente por esta versão. A resposta é publicada sem aprovação prévia.

## O que acontece automaticamente
- Visitas: uma consulta diária, às 09:15 UTC, com visualizações, visitantes únicos dos últimos 14 dias e dados diários. Cada execução guarda uma cópia como artefato por até 90 dias, não é um banco de dados permanente. Baixe os relatórios se quiser preservá-los. Não some visitantes únicos diários para obter visitantes únicos de um período.
- Dúvidas: questões recém-abertas por usuários não identificados como bots recebem uma resposta de IA. Não responde comentários posteriores. Pessoas podem criar questões e provocar chamadas pagas; monitore uso, defina limites financeiros no provedor e desative o fluxo se houver abuso. A IA pode errar e instruções maliciosas podem influenciá-la.
- Revisão: uma vez por semana, até 70 mil caracteres de arquivos de código elegíveis são enviados à API, que gera um relatório. Não roda testes, não altera arquivos e não abre solicitações de alteração. Não é revisão completa de todo o projeto.

Os dados de questões e trechos de código são enviados ao provedor da IA; não use com informações que não deseje compartilhar. Os relatórios seguem as permissões do GitHub Actions. Agendamentos podem atrasar. O pacote foi preparado localmente, mas não foi testado online com suas credenciais ou instalado no GitHub.
