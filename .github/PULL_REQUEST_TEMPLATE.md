## Issue relacionada

<!-- Link para a issue que motivou a mudança, se houver -->
-

---

## Descrição

<!-- O que muda e por quê — não o como -->

---

## Tipo de mudança

- [ ] `feat` — nova funcionalidade
- [ ] `fix` — correção de bug
- [ ] `hotfix` — correção urgente em produção
- [ ] `chore` — manutenção, dependências, config
- [ ] `refactor` — mudança de estrutura sem mudar comportamento
- [ ] `docs` — apenas documentação

---

## Checklist

### Qualidade
- [ ] `ruff check` e `pytest -m "not integration"` passam localmente
- [ ] Cobertura de testes ≥ 80% em `domain/` e `use_cases/`
- [ ] Documentação em `docs/` atualizada quando muda contrato, regra ou schema

### Segurança
- [ ] Sem vulnerabilidades críticas ou altas (Gitleaks / Semgrep / Trivy)
- [ ] Nenhuma variável de ambiente ou secret hardcoded no código

### Revisão
- [ ] Código auto-revisado antes de abrir o PR
- [ ] Título do PR segue o padrão `tipo: descrição curta`

---

## Screenshots

<!-- Se houver mudança visual, adicione prints antes/depois. Caso contrário, remova esta seção. -->

---

## Notas para revisores

<!-- Contexto adicional, decisões de design, áreas de atenção. Caso não haja, remova esta seção. -->
