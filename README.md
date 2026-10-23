# Vitalize - Sistema de Agendamento e Reservas

**Autor:** Igor Rafael Marcelo Morais  
**Disciplina:** ECOT11A - Laboratório de Engenharia de Software, UNIFEI  
**Professor:** Edvard  
**Versão:** 1.2.1 - MVP com recursos avançados e correção de inatividade

**Repositório oficial:** https://github.com/Igorgaah/vitalize-academia (privado)

**Documento de Software:** [abrir PDF de 15 páginas](Documento_de_Software_Vitalize.pdf)

O PDF registra a versão 1.2 de 18/10/2026. A correção de sessão e as evidências complementares de 22/10/2026 estão em [docs/TESTES.md](docs/TESTES.md).

Aplicação para a Academia Vitalize: grade pública, busca por aula/instrutor, reserva e cancelamento de vagas, registro de presença e avaliações de aula e instrutor. A aplicação inclui painel da equipe, perfil e gestão da grade. Os dados de exemplo são fictícios.

## Executar no Windows

Pré-requisito: Python 3.12 ou superior, instalado com o launcher `py`. A instalação das bibliotecas requer internet apenas na primeira execução.

**Atalho:** extraia o pacote e execute `INICIAR_WINDOWS.cmd`. Ele prepara o ambiente e inicia o servidor; depois abra o endereço indicado na janela. Os passos manuais abaixo são uma alternativa.

1. Baixe o projeto e extraia o ZIP em uma pasta local.
2. Abra o Terminal nessa pasta (onde está este README).
3. Crie o ambiente e instale as bibliotecas:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

4. Inicie o sistema:

```powershell
.\.venv\Scripts\python.exe serve.py
```

5. Abra **http://127.0.0.1:5000** no navegador. Deixe o terminal aberto enquanto utiliza o sistema. Use `Ctrl+C` no terminal para parar.

Nas próximas execuções, basta repetir os passos 4 e 5. Não é preciso ativar o ambiente virtual. O banco SQLite e a chave de sessão são criados automaticamente na pasta `instance/` e não entram no controle de versão.

## Executar no Linux/macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python serve.py
```

Acesse o mesmo endereço local. Não é necessário compilar o projeto.

## Contas de demonstração

Todas usam a senha **`Vitalize123!`**. Não reutilize essa senha em contas reais.

| Perfil | E-mail | Permissões |
|---|---|---|
| Aluno | `aluno@vitalize.local` | Reserva, cancelamento, histórico, avaliação, perfil |
| Instrutor Marina | `instrutor@vitalize.local` | Inscritos e presenças das próprias turmas |
| Instrutor Bruno | `bruno@vitalize.local` | Inscritos e presenças das próprias turmas |
| Atendente | `atendente@vitalize.local` | Inscritos e presenças de todas as turmas |
| Gestor | `gestor@vitalize.local` | Gestão da grade, prazo de cancelamento e exclusões solicitadas |

As datas das aulas são criadas em relação ao primeiro início da aplicação. Os horários são armazenados em UTC e apresentados no fuso do dispositivo. O cadastro público cria apenas contas de aluno.

## Demonstração do fluxo central

1. Sem login, consulte a grade, pesquise por “Yoga” e teste os filtros de categoria.
2. Entre como aluno e reserve uma aula futura. Confira a redução de vagas e a reserva em “Minhas reservas”.
3. Cancele a reserva. A vaga volta a ficar disponível. O prazo padrão é de **60 minutos** antes do início, configurável pela gestão; o instante exato do limite é aceito.
4. Em “Minhas reservas”, avalie “Yoga - Aula concluída”, que já tem presença confirmada. Informe duas notas de 1 a 5 e comentário opcional.
5. A reserva “Funcional - Confirmar presença” começa sem presença confirmada: a avaliação fica bloqueada.
6. Saia e entre como atendente (ou instrutor Bruno), vá ao painel da equipe e confirme a presença nessa aula concluída.
7. Volte à conta do aluno: a avaliação será liberada. Uma segunda avaliação da mesma participação é bloqueada.
8. Como gestor, crie uma aula futura, edite-a e exclua-a. Aulas com histórico de reservas só podem ser canceladas manualmente quando ainda futuras; a exclusão física é bloqueada.
9. No perfil do aluno, solicite a exclusão com a senha. Na gestão, a solicitação aparece para processamento. A exclusão remove do banco ativo a conta, as reservas e as avaliações e libera vagas futuras.

### Rascunho e falha de conexão

O formulário de avaliação salva as notas e o comentário no `localStorage`, em uma chave por usuário/reserva. Os dados ficam no navegador até o envio bem-sucedido. Se o envio falhar, o formulário permanece preenchido e oferece nova tentativa. Para demonstrar, abra a avaliação e preencha o texto, pare o servidor e tente enviar; reinicie e reenvie. Em computadores compartilhados, use um perfil de navegador separado; o rascunho só é removido automaticamente após o envio.

## Regras implementadas

- Transação `BEGIN IMMEDIATE` serializa a verificação de capacidade e a gravação da reserva. Um índice único parcial impede duas reservas ativas do mesmo aluno na mesma aula.
- A avaliação exige no servidor: reserva do aluno, presença confirmada, aula terminada e ausência de avaliação anterior. A restrição `UNIQUE` também protege a persistência.
- Somente o instrutor responsável, atendente ou gestor confirma presença, após o início da aula. O registro é finalizado uma vez e não é alterado por automação.
- Somente o gestor cria, edita, exclui ou cancela aulas. Com inscritos, o horário e o instrutor não podem mudar; a capacidade não pode ficar abaixo da ocupação.
- Senhas usam bcrypt com custo 12; sessão expira após 30 minutos sem requisições de interação do usuário. O polling e os arquivos estáticos não renovam esse prazo. As mutações exigem token CSRF; o cadastro público não permite escolher perfil privilegiado.
- Os dados persistem em SQLite entre reinícios. Não há pagamentos, estoque, fichas de treino, propaganda ou decisões administrativas automáticas. A consulta externa de feriados envia apenas o ano, sem dados dos alunos.

## Indicadores, relatórios e avisos

Como gestor, atendente ou instrutor, abra **Indicadores**. Há métricas de ocupação futura, presenças, avaliações e tabela por aula, atualizadas a cada 5 segundos enquanto a tela estiver ativa. Instrutores veem somente suas aulas. **Baixar relatório CSV** exporta números agregados sem nomes/e-mails dos alunos.

O calendário consulta os feriados da **BrasilAPI** (https://brasilapi.com.br/docs), enviando somente o ano. A resposta fica em cache por 24 horas. Em indisponibilidade, o sistema informa a falha ou identifica a cópia antiga; nenhuma aula é cancelada automaticamente.

O menu **Avisos** mostra confirmações de reserva, cancelamento, presença e avaliação. Os avisos são privados e persistentes. A interface consulta atualizações a cada 5 segundos quando ativa e sem diálogo aberto; notificações do sistema operacional, e-mail e propaganda não são usados.

## Acessibilidade e perda de conexão

Foram adicionados link para pular ao conteúdo, nomes acessíveis para diálogos/campos, foco no título da tela e confirmação operável por teclado. O relatório `docs/acessibilidade.json` registra 11 telas/diálogos com zero violações automáticas no axe-core 4.14.0, revisão do contraste do logotipo e verificações por teclado e árvore de acessibilidade.

Foi executado o teste real: servidor de QA parado durante o envio, erro apresentado com formulário preservado e envio bem-sucedido após reinício. Uma avaliação foi gravada, sem perda do comentário. O teste com leitor de tela real (NVDA/JAWS) ainda requer execução humana; uma auditoria automática não o substitui.

Para repetir a auditoria opcional em ambiente isolado (requer Node.js/npm):

```powershell
npm install --prefix .qa axe-core@4.14.0
.\.venv\Scripts\python.exe tests\ui_server.py --db .qa/ui.db --port 5055 --axe .qa/node_modules/axe-core/axe.min.js --results .qa/results --pid .qa/ui.pid
```

Abra `http://127.0.0.1:5055`. Use **Auditar tela** ou `Ctrl+Alt+A` dentro dos diálogos. As rotas `/__qa` existem somente nesse servidor de testes e não são habilitadas no `serve.py`.

## Testes automatizados

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests\load_check.py docs\carga.json
.\.venv\Scripts\python.exe tests\http_load.py docs\carga-http.json
```

Em Linux/macOS, substitua o caminho do Python por `.venv/bin/python`.

A suíte verifica autenticação, expiração, CSRF, persistência, reservas, disputa concorrente pela última vaga, cancelamento, permissões, presença, avaliações e gestão. Há dois ensaios: o original em processo e o novo por HTTP/TCP real com Waitress, 40 logins reais e 16 threads. Este último mede a resposta pela conexão local, incluindo cookies e CSRF, sem renderização do navegador nem rede pública. Resultados obtidos estão em `docs/carga.json` e `docs/TESTES.md`. O workflow em `.github/workflows/tests.yml` executa a suíte após push/PR; a primeira execução remota concluiu com [sucesso em 36 segundos](https://github.com/Igorgaah/vitalize-academia/actions/runs/39179592932). A proteção de branch ainda depende de configuração.

Verificação de 22/10/2026: **44 testes aprovados**, incluindo regressões de expiração durante polling e renovação por requisições de interação.

Para reproduzir a falha de conexão e gerar as capturas reais (opcional, requer Node.js/npm):

```powershell
npm install --prefix .qa playwright
node tests/ui_connection.mjs
```

No Windows, o teste usa Microsoft Edge instalado. Em outros ambientes, instale o Chromium com `npx --prefix .qa playwright install chromium`. O teste cria banco e servidor de QA isolados em porta temporária, encerra e reinicia esse servidor e grava `docs/teste-conexao.png`, `docs/teste-reenvio.png` e `docs/teste-conexao.json`. Também verifica o retorno à tela pública quando a sessão expira. Para salvar em outro diretório, use `node tests/ui_connection.mjs .qa/evidencias`.

## Estrutura

```text
app.py                 Rotas HTTP, autenticação, autorização e sessão
services.py            Regras de negócio e transações
advanced.py            Indicadores, relatório e integração BrasilAPI
serve.py               Servidor WSGI Waitress
database.py            Esquema SQLite e carga fictícia inicial
static/                Interface HTML, CSS e JavaScript
tests/                 Testes de integração/domínio e ensaio de carga
docs/                  UML editável, quadro Kanban, API e resultados
.github/workflows/     Configuração de integração contínua
```

Documentação da API: [docs/API.md](docs/API.md). Plano e limites: [docs/ESCOPO.md](docs/ESCOPO.md). Diagramas editáveis: [docs/UML.md](docs/UML.md). Kanban local: abra `docs/kanban.html` no navegador.

## Limites e evolução

Este MVP é executado localmente, com dados fictícios. A execução padrão usa Waitress, um servidor WSGI, restrito a 127.0.0.1. Não há hospedagem pública configurada. Recuperação de senha por e-mail, monitoramento, hospedagem, revisão independente e homologação com usuários reais são evoluções pendentes. O ensaio por HTTP real valida a carga controlada descrita em `docs/carga-http.json`; não representa latência de rede pública nem certifica acessibilidade ou conformidade jurídica.

O prazo de exclusão de 7 dias é uma regra operacional escolhida para o protótipo; não é uma afirmação de prazo legal. Backups externos, caso criados pelo operador, exigem política própria de retenção e exclusão. Não use dados reais antes de revisar essas questões.

Para uma instalação limpa sem as contas fictícias, configure `VITALIZE_DEMO=0` antes da criação do banco. Nesse modo não existe gestão inicial: o provisionamento seguro de usuários privilegiados é uma tarefa de implantação futura. Para uso acadêmico, mantenha o modo padrão de demonstração.

## Entrega no SIGAA

1. Use o link **https://github.com/Igorgaah/vitalize-academia** na entrega 2.
2. O repositório é privado: conceda acesso de leitura ao professor antes de enviar o link.
3. Envie o Documento de Software PDF como entrega 1. O envio no SIGAA deve ser realizado pelo aluno.

Checklist e materiais de entrega: [docs/ENTREGA.md](docs/ENTREGA.md).

Para baixar o código, entre na conta autorizada, abra **Code → Download ZIP**, extraia e siga as instruções de execução acima. Uma nova máquina precisa instalar as dependências antes de iniciar. Este repositório disponibiliza o código executável localmente; não há implantação pública da aplicação.
