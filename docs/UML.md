# Modelos UML da Vitalize

Modelos do domínio implementado, elaborados em substituição ao Lab 3 (que descreve o SAM). Os diagramas abaixo são editáveis em Mermaid e também estão desenhados no Documento de Software PDF. Aula representa uma ocorrência com data, instrutor e capacidade; não existe uma entidade Turma separada neste MVP. Classes são conceituais e se mapeiam às tabelas e serviços, sem exigir uma classe Python para cada entidade.

## 1. Casos de uso

```mermaid
flowchart LR
 V["Visitante"] --- C1([Consultar e buscar grade pública])
 V --- C2([Cadastrar-se / autenticar-se])
 A["Aluno"] --- C1
 A --- C2
 A --- C3([Reservar vaga])
 A --- C4([Cancelar própria reserva])
 A --- C5([Consultar histórico e avaliar participação])
 A --- C6([Editar perfil / solicitar exclusão])
 I["Instrutor / Atendente"] --- C7([Listar inscritos / registrar presença])
 G["Gestor"] --- C7
 G --- C8([Gerenciar grade e prazo de cancelamento])
 G --- C9([Processar exclusão solicitada])
 A --- C10([Consultar avisos privados])
 I --- C11([Consultar indicadores / exportar CSV])
 G --- C11
 I --- C12([Consultar feriados BrasilAPI])
 G --- C12
 subgraph Vitalize
 C1
 C2
 C3
 C4
 C5
 C6
 C7
 C8
 C9
 C10
 C11
 C12
 end
```

Autenticação é pré-condição para ações restritas; não é modelada como uma nova execução de login incluída em cada ação. Instrutor acessa apenas suas turmas; atendente e gestor acessam todas. Todos os perfis autenticados podem editar o próprio perfil.

## 2. Classes do domínio

```mermaid
classDiagram
 class Usuario {
  +int id
  +string nome
  +string email
  -bytes senhaHash
  +Perfil perfil
  +bool exclusaoSolicitada
  +autenticar()
  +editarPerfil()
 }
 class Aula {
  +int id
  +string titulo
  +string categoria
  +datetime inicioUTC
  +int duracaoMin
  +int capacidade
  +StatusAula status
  +vagasRestantes()
 }
 class Reserva {
  +int id
  +datetime criadaEm
  +StatusReserva status
  +reservar()
  +cancelar()
  +confirmarPresenca()
 }
 class Avaliacao {
  +int id
  +int notaAula
  +int notaInstrutor
  +string comentario
  +datetime criadaEm
  +registrar()
 }
 class Notificacao {
  +int id
  +string mensagem
  +datetime criadaEm
  +bool lida
  +marcarComoLida()
 }
 class Configuracao {
  +int antecedenciaCancelamentoMin
 }
 Usuario "1" --> "0..*" Aula : instrutor responsavel
 Usuario "1" --> "0..*" Reserva : aluno titular
 Usuario "1" --> "0..*" Notificacao : recebe avisos privados
 Aula "1" --> "0..*" Reserva : recebe
 Reserva "1" --> "0..1" Avaliacao : habilita
```

Perfil = student, instructor, attendant, owner. StatusAula = scheduled, cancelled. StatusReserva = confirmed, cancelled, present, absent. A avaliação não altera o status persistido present; “Avaliada” é um subestado derivado da existência da avaliação.

## 3. Sequência - reservar a última vaga

```mermaid
sequenceDiagram
 actor A as Aluno
 participant I as Interface
 participant S as API / Serviços
 participant B as SQLite
 A->>I: Selecionar aula / Reservar
 I->>S: POST /api/reservations + cookie + CSRF
 S->>S: Validar sessão e perfil de aluno
 S->>B: BEGIN IMMEDIATE (escrita serializada)
 S->>B: Consultar aula, duplicidade e ocupação
 B-->>S: Dados atuais
 alt aula futura ativa, sem duplicidade e com vaga
  S->>B: INSERT reserva confirmed e notificacao
  S->>B: COMMIT
  S-->>I: 201 + identificador
  I->>S: GET /api/classes e /api/reservations
  S-->>I: Estado atualizado
  I-->>A: Confirmar reserva e exibir vagas
 else lotada / duplicada / aula indisponível
  S->>B: ROLLBACK
  S-->>I: 409 + mensagem
  I-->>A: Explicar indisponibilidade
 end
```

Falha de autenticação/CSRF é rejeitada antes da transação. Uma segunda requisição de escrita aguarda a primeira e lê a ocupação já atualizada.

## 4. Máquina de estados - participação do aluno

```mermaid
stateDiagram-v2
 [*] --> Confirmada: reservar [aula futura e vaga]
 Confirmada --> Cancelada: aluno cancela [dentro do prazo]
 Confirmada --> Cancelada: gestor cancela aula futura
 Confirmada --> Presente: equipe registra presença [aula iniciada]
 Confirmada --> Ausente: equipe registra ausência [aula iniciada]
 state Presente {
  [*] --> NaoAvaliada
  NaoAvaliada --> Avaliada: enviar avaliação [aula terminada]
 }
 Cancelada --> [*]
 Ausente --> [*]
```

Sem registro da equipe, a reserva permanece Confirmada mesmo após a aula. Não existe transição automática para Ausente. Uma nova reserva após cancelamento cria outro registro Confirmado. Exclusão solicitada remove os registros do banco ativo; é um fluxo administrativo de dados, externo ao ciclo normal da participação.

Os indicadores e o CSV são consultas agregadas das entidades existentes. O cache da BrasilAPI é técnico (tabela external_cache), sem dados dos alunos. Avisos da participação são gravados na mesma transação de cada evento. Atualização da interface por polling a cada 5 segundos enquanto ativa.
