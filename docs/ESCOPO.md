# Consolidação e decisões do MVP

Fontes: Labs 1, 2 e 4 da Academia Vitalize e roteiro do projeto final fornecidos pelo aluno. O Lab 3 descreve o Sistema de Ajuste de Matrícula (SAM), de domínio diferente; seus diagramas não foram incorporados. Os quatro modelos UML da Vitalize foram elaborados para a implementação entregue.

RF001 (reservar) e RF002 (avaliar), RNF001–RNF008, RE001 e RN001–RN003 preservam os identificadores do Lab 2. RF003–RF012 complementam lacunas que estavam apenas implícitas na entrevista/matriz: grade pública, autenticação, cancelamento, histórico, presença, busca, perfil, gestão, privacidade e prazo configurável.

Prazo inicial de cancelamento: 60 minutos, configurável de 0 a 1440 pela gestão; o cliente ainda deve homologar o valor. Duas notas inteiras de 1 a 5 são usadas para distinguir aula e instrutor. Comentário é opcional. Presença pode ser finalizada após o início; avaliação só após o término. São decisões de projeto para tornar os requisitos testáveis, sem indicação de aprovação real pelo proprietário.

O Lab 4 é um plano de produto de 31 histórias / 136 pontos / cerca de 15 semanas para uma equipe hipotética. O MVP individual concentra o núcleo acadêmico em quatro ciclos equivalentes às aulas 5–8; não se declara a execução das sete sprints, aprovação de PR por terceiros, homologação do cliente, deploy nem monitoramento. Recuperação por e-mail, alertas, implantação e revisão externa permanecem no backlog. A restrição da entrevista de não enviar propaganda prevalece sobre qualquer proposta futura de opt-in: este MVP não tem comunicação promocional.

Segurança implementada: bcrypt custo 12, sessão expira após 30 minutos de inatividade, validação de permissão e elegibilidade no servidor, CSRF, cabeçalhos de segurança e restrições no banco. A aplicação não integra serviços externos e não envia dados a terceiros. Isso não equivale a certificação de conformidade com a LGPD; operação real depende de validação jurídica/operacional, política de retenção e revisão de implantação.

A entrega inclui código, README, documentação de API, UML, Kanban e resultados de testes. Repositório oficial privado: https://github.com/Igorgaah/vitalize-academia. O acesso do avaliador deve ser concedido pelo proprietário da conta antes da entrega. A submissão no SIGAA continua sob responsabilidade do aluno.
