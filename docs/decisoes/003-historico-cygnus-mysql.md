# 003 — Histórico em Cygnus + MySQL

**Situação:** aceita · **Requisitos:** RF7

## Contexto
O painel e a avaliação precisam de séries de todos os atributos. O Orion guarda só o valor atual.

## Decisão
Uma subscrição no Orion ("Historico da estufa para o Cygnus") notifica o Cygnus NGSI 3.11, que grava cada atributo em linhas no MySQL 8.0 (modo `row`). O Grafana lê o MySQL.

## Alternativas
- **QuantumLeap + CrateDB:** é o caminho mais comum no FIWARE para séries temporais e tem API de consulta. Não fazia parte da pilha da disciplina, e o CrateDB pede mais memória.
- **O gêmeo gravando o histórico:** simples, mas mistura duas responsabilidades e perde o histórico quando o gêmeo cai.

## Por quê
O Cygnus e o MySQL já vinham na Base do professor (`fiware/`). O Grafana tem fonte MySQL nativa, e consultas SQL são fáceis de explicar no artigo.

## Custo
O modo `row` guarda o valor como texto: as consultas do painel convertem com `CAST`. Cada medida vira ~30 linhas no MySQL. O Cygnus é Java e é o serviço mais pesado da pilha.
