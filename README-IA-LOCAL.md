# ZENTRA AI — Ollama local

A IA permanece como a única integração real do ambiente demonstrativo. O backend envia ao modelo local os incidentes e indicadores simulados do cenário NOC.

```bash
ollama serve
ollama pull llama3.2:3b
```

Configuração em `backend/.env`:

```env
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2:3b
AI_TIMEOUT=120
```

No dashboard, abra **ZENTRA AI** e clique em **Analisar cenário completo** ou selecione um incidente específico. A análise é gerada pelo modelo em execução; se Ollama estiver desligado ou o modelo não estiver instalado, o dashboard informa a indisponibilidade sem simular uma resposta.
