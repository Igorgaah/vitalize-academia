# Verificação do MVP - 18/10/2026

Ambiente: Windows, Python 3.12, Flask 3.1.3, bcrypt 5.0.0, SQLite local. Dados exclusivamente fictícios.

**Suíte automatizada:** 29 casos aprovados em 24,81 segundos. Os casos parametrizados de valores inválidos são contados individualmente. A suíte também passou no GitHub Actions após a publicação: [execução #1, sucesso em 36 segundos](https://github.com/Igorgaah/vitalize-academia/actions/runs/39179592932).

| Grupo | Evidência |
|---|---|
| Autenticação | Cadastro, hash bcrypt custo 12, e-mail duplicado, senha inválida, erro genérico, logout, expiração após 30 minutos |
| Proteção | CSRF, acesso por perfil, isolamento de reservas e turmas, cabeçalhos de segurança |
| Reservas | Reserva e liberação de vaga, duplicidade, aula passada/inexistente, 16 concorrentes disputando uma única vaga |
| Cancelamento | Rejeição após o limite e manutenção da reserva |
| Avaliações | Presença obrigatória no servidor, duas notas válidas, bloqueio de duplicidade e valores fora da faixa |
| Gestão | CRUD de aulas, cancelamento manual, capacidade mínima, ajuste do prazo, perfil e exclusão solicitada |
| Persistência | Reserva mantida ao recriar a aplicação com o mesmo banco |

## Carga simulada

Método: API Flask em processo, 40 alunos fictícios, 16 threads, SQLite temporário, sessão autenticada previamente simulada. Não inclui latência de rede, renderização do navegador, login ou infraestrutura de produção. O percentil 95 é o elemento de ordem 38 em 40 observações.

| Operação | Requisições | Sucessos | Conflitos esperados | P50 | P95 | Máximo |
|---|---:|---:|---:|---:|---:|---:|
| Reservas / 10 vagas | 40 | 10 | 30 | 28,82 ms | 501,89 ms | 742,60 ms |
| Avaliações elegíveis | 40 | 40 | 0 | 85,11 ms | 627,79 ms | 728,54 ms |

Ocupação final: **10/10**, sem overbooking. Os resultados locais ficaram abaixo de 2 segundos; a meta em pico real permanece sujeita a teste completo de implantação.

## Verificação pelo navegador

- Consulta pública, login de aluno e criação de reserva: aprovados.
- Reserva visível em “Minhas reservas” e quantidade de vagas atualizada: aprovados.
- Avaliação bloqueada para participação sem presença: interface apresenta o estado de espera; API também verificada pela suíte.
- Duas notas e comentário preservados ao recarregar a página e reabrir o formulário: aprovado.
- Envio da avaliação e exibição das notas/comentário no histórico: aprovado.

Falha real de conexão com parada do servidor, leitor de tela e homologação com usuários da academia devem ser executados conforme o roteiro manual; não são apresentados como aprovados sem execução. O rascunho é preservado por implementação e pela verificação de recarregamento, mas o cenário de perda de conexão ainda exige essa validação complementar.
