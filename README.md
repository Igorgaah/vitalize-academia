# Vitalize

Sistema de agendamento de aulas para a Academia Vitalize. O aluno consulta os horários, reserva uma vaga e acompanha suas participações. A equipe registra as presenças, e o gestor organiza a grade.

Projeto desenvolvido por **Igor Rafael Marcelo Morais**, na disciplina **ECOT11A — Laboratório de Engenharia de Software**, da UNIFEI, com o professor Edvard.

![Página inicial da Vitalize](docs/imagens/inicio.png)

## O que já funciona

- Cadastro, login e edição de perfil.
- Consulta de aulas por categoria, nome ou instrutor.
- Reserva de vagas, cancelamento e histórico do aluno.
- Registro de presença pela equipe e avaliação de aula e instrutor.
- Cadastro, edição e cancelamento de aulas pelo gestor.
- Indicadores de ocupação, relatório CSV e avisos sobre as participações.
- Consulta de feriados pela BrasilAPI.

As reservas respeitam o limite de vagas. O cancelamento tem antecedência padrão de 60 minutos, que pode ser alterada pelo gestor. Para avaliar, o aluno precisa ter presença confirmada e a aula já deve ter terminado.

## Telas do sistema

As capturas abaixo foram feitas com a aplicação rodando e as contas de demonstração.

| Grade de aulas | Minhas reservas |
| --- | --- |
| ![Grade com filtros, horários e vagas disponíveis](docs/imagens/grade-de-aulas.png) | ![Reservas do aluno, com opções de cancelamento e avaliação](docs/imagens/minhas-reservas.png) |

O painel da gestão reúne ocupação, presenças e avaliações. Os dados podem ser exportados em CSV.

![Indicadores da academia no perfil de gestor](docs/imagens/indicadores.png)

## Como executar

É necessário ter **Python 3.12 ou superior**. A interface usa HTML, CSS e JavaScript, sem etapa de compilação.

### Windows

Baixe ou clone o repositório e abra a pasta do projeto. O caminho mais rápido é executar **`INICIAR_WINDOWS.cmd`**: ele cria o ambiente, instala as dependências e inicia o servidor.

Para fazer pelo terminal:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe serve.py
```

### Linux ou macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python serve.py
```

Abra **http://127.0.0.1:5000** no navegador. Deixe o terminal aberto durante o uso e pressione `Ctrl+C` para encerrar.

Nas próximas vezes, basta executar `serve.py` com o Python da `.venv`. A instalação das dependências precisa de internet. O banco SQLite e a chave de sessão são criados na pasta `instance/`, e os dados continuam salvos depois de reiniciar o servidor.

## Contas para testar

Na primeira execução, o sistema cria aulas e usuários fictícios. Todas as contas abaixo usam a senha **`Vitalize123!`**.

| Perfil | E-mail | Acesso |
| --- | --- | --- |
| Aluno | `aluno@vitalize.local` | Reservas, avaliações e perfil |
| Instrutora Marina | `instrutor@vitalize.local` | Inscritos e presenças das próprias aulas |
| Instrutor Bruno | `bruno@vitalize.local` | Inscritos e presenças das próprias aulas |
| Atendente | `atendente@vitalize.local` | Inscritos e presenças de todas as aulas |
| Gestor | `gestor@vitalize.local` | Grade, configurações e solicitações de exclusão |

Para conhecer o fluxo principal:

1. Entre como aluno, escolha uma aula futura e reserve uma vaga.
2. Abra **Minhas reservas** para conferir ou cancelar a reserva.
3. Avalie **Yoga - Aula concluída**, que já tem presença confirmada nos dados de exemplo.
4. Entre como atendente e confirme a presença em **Funcional - Confirmar presença**. Ao voltar à conta do aluno, a avaliação dessa aula estará disponível.
5. Entre como gestor para cadastrar uma aula e consultar os indicadores.

Os horários aparecem no fuso do dispositivo. As datas de demonstração são definidas quando o banco é criado pela primeira vez.

## Tecnologias e organização

O servidor usa **Python, Flask e Waitress**, com **SQLite** para persistência e **bcrypt** para as senhas. As permissões e regras de reserva são verificadas no servidor. As requisições de escrita exigem token CSRF, e as consultas automáticas não prolongam o prazo de expiração da sessão.

```text
app.py          Rotas, autenticação e sessão
services.py     Reservas, cancelamentos, presenças e avaliações
advanced.py     Indicadores, relatórios e consulta à BrasilAPI
database.py     Banco de dados e carga de demonstração
serve.py        Inicialização do servidor
static/         HTML, CSS e JavaScript da interface
tests/          Testes automatizados e ferramentas de QA
docs/           Documentação, diagramas e capturas de tela
```

## Testes

Depois de preparar o ambiente:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Em Linux ou macOS, use `.venv/bin/python` no lugar do executável do Windows.

A última verificação registrada, de **10/12/2026**, teve **44 testes aprovados** em um clone limpo deste repositório. A suíte cobre autenticação, permissões, reservas concorrentes, cancelamento, presença, avaliação e persistência. Os resultados de carga e acessibilidade estão em [docs/TESTES.md](docs/TESTES.md).

<details>
<summary>Testes de carga e de interface</summary>

Para repetir o ensaio de carga por HTTP:

```powershell
.\.venv\Scripts\python.exe tests/http_load.py
```

O teste de interface usa Node.js e Playwright. Ele encerra um servidor de QA, tenta enviar uma avaliação e confirma que as notas e o comentário continuam preenchidos. Depois reinicia o servidor e repete o envio.

```powershell
npm install --prefix .qa playwright
node tests/ui_connection.mjs .qa/evidencias
```

No Windows, esse teste usa o Microsoft Edge instalado. Nos demais ambientes, instale o Chromium com `npx --prefix .qa playwright install chromium`. O banco e o servidor de QA são separados da aplicação usada normalmente.

Para executar a auditoria de acessibilidade:

```powershell
npm install --prefix .qa axe-core@4.14.0
.\.venv\Scripts\python.exe tests/ui_server.py --db .qa/ui.db --port 5055 --axe .qa/node_modules/axe-core/axe.min.js --results .qa/results --pid .qa/ui.pid
```

Abra `http://127.0.0.1:5055` e use **Auditar tela**, ou `Ctrl+Alt+A` dentro dos diálogos. As rotas de auditoria só existem nesse servidor de testes.

</details>

## Documentação

- [Documento de Software — PDF de 16 páginas](Documento_de_Software_Vitalize.pdf)
- [Diagramas UML](docs/UML.md)
- [Documentação da API](docs/API.md)
- [Quadro Kanban](docs/kanban.html) — baixe e abra no navegador.
- [Escopo e decisões do projeto](docs/ESCOPO.md)
- [Testes e evidências](docs/TESTES.md)
- [Orientações para a entrega acadêmica](docs/ENTREGA.md)

O PDF corresponde à versão 1.3, de 10/12/2026. O Apêndice, na página 16, traz o passo a passo para baixar, executar e verificar o projeto.

## Próximos passos

O projeto está preparado para demonstração local, com dados fictícios. Ainda faltam recuperação de senha por e-mail, validação dos fluxos com a academia, teste com leitor de tela e preparação da hospedagem. Pagamentos, mensalidades e fichas de treino ficam fora do escopo atual.
