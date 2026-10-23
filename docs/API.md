# API do MVP Vitalize

Todas as rotas retornam JSON, exceto `/` e `/static/`. Erros de domínio usam `{"error":"mensagem"}`. Sessão em cookie assinado, `HttpOnly`, `SameSite=Strict`. Requisições de escrita exigem `Content-Type: application/json` e `X-CSRF-Token` obtido em `GET /api/session`; atualize o token após login/cadastro/logout. Sem autenticação: 401; sem permissão/CSRF: 403; inexistente: 404; conflito: 409; entrada inválida: 400.

A sessão expira após 1.800 segundos sem requisições de interação à API. Consultas GET automáticas de avisos, reservas e indicadores enviam `X-Background-Poll: 1` e não renovam o prazo; arquivos estáticos também não renovam. Requisições de interação antes do limite renovam a sessão. Ao receber 401 no polling, a interface atualiza o estado da conta e informa que é necessário entrar novamente.

| Método e rota | Acesso | Conteúdo / efeito |
|---|---|---|
| GET /api/session | Público | Usuário atual, token CSRF, prazo de cancelamento e modo demo |
| GET /api/classes | Público | Aulas com instrutor, ocupação e médias; não retorna inscritos |
| POST /api/register | Público + CSRF | name, email, password; cria aluno e inicia sessão |
| POST /api/login | Público + CSRF | email, password; inicia sessão |
| POST /api/logout | Sessão/CSRF | Encerra sessão |
| GET /api/reservations | Aluno | Reservas e avaliações do próprio aluno |
| POST /api/reservations | Aluno | class_id inteiro; reserva vaga, retorna id |
| POST /api/reservations/{id}/cancel | Aluno | Cancela a própria reserva dentro do prazo |
| POST /api/reservations/{id}/review | Aluno | class_rating e instructor_rating inteiros 1–5; comment opcional até 1000 caracteres |
| GET /api/staff | Equipe | Inscritos; instrutor limitado às próprias turmas |
| POST /api/staff/{id}/attendance | Equipe | status: present ou absent; requer aula iniciada e reserva confirmed |
| PUT /api/profile | Autenticado | name, email, current_password; new_password opcional |
| POST /api/profile/deletion | Aluno | password; registra pedido de exclusão |
| GET /api/admin | Gestor | Instrutores disponíveis e solicitações de exclusão |
| POST /api/admin/classes | Gestor | title, category, instructor_id, starts_at ISO 8601 com fuso, duration 15–240, capacity 1–500 |
| PUT /api/admin/classes/{id} | Gestor | Mesmos campos; apenas aulas futuras, com restrições se houver inscritos |
| DELETE /api/admin/classes/{id} | Gestor | Exclui somente aula sem histórico de reservas |
| POST /api/admin/classes/{id}/cancel | Gestor | Cancela manualmente aula futura e suas reservas confirmed |
| PUT /api/admin/settings | Gestor | cancel_minutes inteiro de 0 a 1440 |
| DELETE /api/admin/users/{id} | Gestor | Processa pedido de exclusão de aluno e remove dados associados |

As notas são separadas para aula e instrutor. A média da aula considera suas avaliações; a média do instrutor considera todas as avaliações vinculadas às suas aulas. Os comentários só aparecem ao próprio aluno neste MVP.

## Recursos avançados (versão 1.1.0)

| Método e rota | Acesso | Conteúdo / efeito |
|---|---|---|
| GET /api/dashboard | Equipe | Indicadores de ocupação, presenças, ausências e avaliações; instrutor limitado às próprias aulas |
| GET /api/reports/classes.csv | Equipe | Relatório agregado CSV, com mesma restrição por instrutor, sem dados pessoais dos alunos e proteção de fórmulas |
| GET /api/holidays/{ano} | Equipe | BrasilAPI: somente o ano é enviado ao serviço; cache de 24 h, timeout de 4 s e fallback identificado como desatualizado |
| GET /api/notifications | Autenticado | Até 30 avisos do próprio usuário e contagem de não lidos; interface consulta a cada 5 s quando ativa |
| POST /api/notifications/read | Autenticado | through_id inteiro: marca como lidos somente os próprios avisos até esse identificador |

O calendário aceita anos de 1900 a 2199. Falha sem cache retorna 503 com mensagem explícita e não impede reservas. Não há cancelamento automático em feriados. Avisos são persistidos na mesma transação da reserva, cancelamento, presença ou avaliação. São comunicações internas; não há e-mail nem publicidade.
