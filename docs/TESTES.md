# Verificação da versão 1.3 - 10/12/2026

O repositório público foi clonado sem login em uma pasta nova e preparado com os comandos do README (Windows 11, Python 3.14.7). Resultado da suíte: **44 testes automatizados aprovados em 43,09 segundos**.

Com o servidor iniciado por `serve.py` e um banco novo, os fluxos foram percorridos pela API com as contas de demonstração: página inicial e grade pública, cadastro e login de conta nova, recusa de senha errada, reserva, recusa de reserva duplicada, atualização das vagas, histórico, cancelamento, edição de perfil, avaliação de aula concluída, recusa de avaliação sem presença, confirmação de presença pela atendente, aviso ao aluno, bloqueio da área da equipe para o aluno, criação, edição e exclusão de aula pelo gestor, alteração do prazo de cancelamento, indicadores, relatório CSV e consulta real à BrasilAPI (14 feriados de 2026). Depois de reiniciar o servidor, o perfil editado e a avaliação continuavam salvos. Nenhuma falha do sistema foi encontrada.

No mesmo dia, o roteiro do Apêndice do Documento de Software (página 16) foi percorrido na interface, em navegador, com banco novo: grade e filtros, cadastro, reserva, cancelamento, edição de perfil com reinício do servidor, avaliação, confirmação de presença pela atendente com aviso ao aluno, criação, edição e cancelamento de aula, prazo de cancelamento, indicadores, relatório CSV e feriados de 2026 e 2027. Os oito passos tiveram o resultado esperado, sem erros no console do navegador nem no servidor.

# Verificação da versão 1.2.1 - 22/10/2026

Dados fictícios. Verificação atual: Windows 11, Python 3.14.7, Flask 3.1.3, bcrypt 5.0.0, SQLite e Waitress 3.0.2. Os ensaios históricos de carga e acessibilidade abaixo foram registrados em 18/10/2026 com Python 3.12.14.

**44 testes automatizados aprovados em 42,38 segundos**, executados localmente em 22/10/2026. Cenários: autenticação/hash/sessão, CSRF, reserva/concorrência/cancelamento, presença, avaliação, permissões, perfil, exclusão, CRUD, persistência, indicadores por instrutor, privacidade dos avisos, CSV e cache/falha da integração. Casos parametrizados são contados individualmente. O PDF da versão 1.2 mantém o resultado histórico de 39 testes; os cinco novos casos cobrem a correção de inatividade. Execuções remotas anteriores: https://github.com/Igorgaah/vitalize-academia/actions; este resultado atual é local.

## Expiração por inatividade

As consultas automáticas GET passam a enviar `X-Background-Poll: 1`. O servidor não renova `last_seen` para essas consultas nem para arquivos estáticos. Requisições de interação à API continuam renovando o prazo, desde que a sessão ainda esteja válida.

- Avisos, reservas e indicadores: consulta automática aceita em 1.799 s e recusada no limite exato de 1.800 s, sem interação intermediária.
- Consulta de interação em 1.799 s: renova a sessão e permite consulta automática em 1.801 s.
- Arquivo CSS em 1.799 s: não impede a expiração em 1.800 s.
- Navegador: header de polling conferido e sessão de QA envelhecida para validar retorno à tela pública com botão Entrar. Somente o cookie de demonstração isolado foi alterado.

## Desempenho com HTTP/TCP real

`tests/http_load.py` inicia Waitress com 16 threads em porta temporária de 127.0.0.1 e banco descartável. Os 40 alunos fazem login real com e-mail/senha, cookie e CSRF. Tempos medidos do POST até leitura da resposta JSON. Login medido separadamente: máximo 551,68 ms.

| Operação | Tentativas | Sucessos | Conflitos | P50 | P95 | Máximo |
|---|---:|---:|---:|---:|---:|---:|
| Reservas / 10 vagas | 40 | 10 | 30 | 27,62 ms | 606,38 ms | 613,33 ms |
| Avaliações elegíveis | 40 | 40 | 0 | 70,64 ms | 914,04 ms | 1.159,65 ms |

Ocupação final: **10/10, sem overbooking**. Todas as reservas/avaliações ficaram abaixo de 2 segundos nesse cenário. Não mede rede pública, renderização ou infraestrutura de nuvem. Resultado: `docs/carga-http.json`. O ensaio anterior em processo permanece em `docs/carga.json`.

## Falha real de conexão e reenvio

1. Aluno abriu avaliação elegível, selecionou notas 5/4 e preencheu comentário.
2. O processo do servidor de QA foi encerrado de fato.
3. O envio mostrou erro e manteve as duas notas e o texto.
4. O servidor foi reiniciado com o mesmo banco.
5. O reenvio, sem recarregar o formulário, teve sucesso e a avaliação apareceu no histórico.

**Reexecutado e aprovado em 22/10/2026**, em Microsoft Edge headless 155.0.4283.62. O servidor de QA foi encerrado de fato e reiniciado com o mesmo banco, mantendo a página aberta. Notas 5/4, comentário e rascunho foram preservados; o reenvio gravou exatamente uma avaliação e removeu o rascunho após o sucesso. Não houve erro JavaScript não tratado.

Evidências: [erro com formulário preservado](teste-conexao.png), [reenvio concluído](teste-reenvio.png) e [resultado estruturado](teste-conexao.json). O horário no JSON está em UTC; corresponde a 22/10/2026 no fuso America/Sao_Paulo. Somente dados fictícios e servidor isolado foram usados. Reprodução: `npm install --prefix .qa playwright`, seguido de `node tests/ui_connection.mjs`; detalhes no README.

## Integração, indicadores e avisos

- Consulta real à BrasilAPI para 2026: 14 registros, `stale=false`, conforme `docs/integracao-brasilapi.json`. Envia apenas ano e cabeçalhos genéricos.
- Falhas, resposta inválida, ano, cache, fallback e ausência de alterações automáticas das aulas cobertos por testes determinísticos, sem dependência da rede no CI.
- Indicadores e CSV respeitam as turmas do instrutor e não retornam nomes/e-mails dos alunos.
- Confirmação de presença por sessão independente de atendente gerou aviso no navegador do aluno sem recarregamento, pelo polling de 5 segundos.
- Reserva, cancelamento por teclado e avaliação conferidos pela interface.

## Acessibilidade

**axe-core 4.14.0**, WCAG 2 A/AA e WCAG 2.1 AA. **11 telas/diálogos, zero violações automáticas:** grade, login, reservas, avaliação, perfil, avisos, equipe, gestão, indicadores, nova aula e confirmação. Relatórios: `docs/acessibilidade/`; resumo: `docs/acessibilidade.json`.

O axe pediu revisão manual da letra V do logotipo por ser texto curto. Cores CSS medidas: logo 6,45:1; vagas/branco 7,90:1; vagas/fundo 7,21:1; texto secundário 5,97:1; botão 7,90:1; erro 7,33:1. Não é violação automática confirmada.

Verificações por teclado e árvore acessível: Tab entre e-mail, senha e botão; login por Enter; notas numéricas; Escape fecha diálogo; cancelamento por Tab/Enter; nomes dos diálogos, campos, valores e cabeçalhos identificados.

**Limite:** leitura auditiva NVDA/JAWS não foi executada. Este ambiente permite inspeção do navegador, mas não controle de aplicativos nativos. Automação e árvore acessível não substituem teste com leitor de tela/usuário. Para concluir, executar login, reserva, avaliação e indicadores com NVDA e registrar o resultado. Carga em rede pública e homologação com a academia também dependem de validação externa.
