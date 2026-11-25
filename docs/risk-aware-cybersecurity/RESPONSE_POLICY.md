# Política de seleção de respostas — Fase 7

## 1. Respostas

| Resposta | Efeito | Atuação física |
|---|---|---|
| `NOMINAL` | preserva o comando recebido | não |
| `CYBER_ALERT` | registra evidência CAN | não |
| `AVAILABILITY_RESPONSE` | coordena defesas de autenticação/sessão já existentes | não |
| `LATERAL_PROTECTION` | mistura steering para a referência confiável | sim, se `alpha>0` |
| `LONGITUDINAL_PROTECTION` | frenagem conservadora por TTC | sim, se habilitado |
| `FAIL_SAFE` | frenagem limitada e steering neutro | sim |

## 2. Regras e prioridade

```text
1. FAIL_SAFE            comando nominal inválido ou validação falhou
2. LATERAL_PROTECTION   rCURV ≥ 0,5 persistente por 0,3 s
3. LONGITUDINAL         rTTC ≥ 0,6 persistente e TTC válido e mecanismo habilitado
4. AVAILABILITY         falha de autenticação/política ou rDEADLINE ≥ 0,5
5. CYBER_ALERT          rCAN ≥ 0,3 persistente
6. NOMINAL              caso contrário
```

- persistência: 0,3 s para ativar;
- liberação: 1,0 s abaixo do limiar (histerese);
- evidência isolada (<0,3 s) não ativa resposta;
- manutenção autorizada suprime `AVAILABILITY_RESPONSE`;
- rejeições por cota/capacidade não são evidência cibernética;
- o índice integrado **não** participa da seleção.

## 3. Contexto

- `LATERAL_PROTECTION` só atua com referência operacional; com referência
  privilegiada (offline), a resposta é registrada como shadow e `alpha=0`.
- `LONGITUDINAL_PROTECTION` permaneceu desabilitada no mecanismo (shadow); a
  validação S06 não atingiu o limiar de forma segura.
- `AVAILABILITY_RESPONSE` não altera autorização, sessões ou ECU; apenas
  registra a coordenação com as defesas das Fases 3–5.
- `CYBER_ALERT` nunca altera o comando.

## 4. Justificativa

As regras separam evidência de ameaça, disponibilidade, consequência física e
falha de segurança. A prioridade evita que proximidade física legítima
(`rTTC`) mascare evidência cibernética; por isso o longitudinal só entra quando
habilitado. A autoridade gradual permite intervenção proporcional e reversível.

## 5. Limitações

- limiares definidos antes da campanha, não otimizados;
- a política não distingue ataque de falha legítima além das evidências;
- rTTC mede proximidade, não intenção;
- rCURV depende de referência confiável;
- não há priorização entre clientes ou manobras.
