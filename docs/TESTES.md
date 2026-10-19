# Verificação da versão 1.1.0 - 18/10/2026

Dados fictícios. Windows 11, Python 3.12.14, Flask 3.1.3, bcrypt 5.0.0, SQLite e Waitress 3.0.2.

**39 testes automatizados aprovados em 36,10 segundos.** Cenários: autenticação/hash/sessão, CSRF, reserva/concorrência/cancelamento, presença, avaliação, permissões, perfil, exclusão, CRUD, persistência, indicadores por instrutor, privacidade dos avisos, CSV e cache/falha da integração. Casos parametrizados são contados individualmente. Execuções remotas: https://github.com/Igorgaah/vitalize-academia/actions.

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

**Aprovado.** Evidências locais no pacote: `docs/teste-conexao.png` e `docs/teste-reenvio.png`. Somente dados fictícios e servidor isolado foram usados.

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
