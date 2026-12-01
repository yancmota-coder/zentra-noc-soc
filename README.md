# ZENTRA NOC v0.5.1 — ambiente de demonstração

O ZENTRA foi preparado para uma apresentação com foco principal em **monitoramento de redes**. O dashboard é preenchido por um cenário de empresa fictícia: inventário, interfaces, tráfego, latência, perda de pacotes, topologia, incidentes, SOC e relatórios.

> **Transparência:** todos os dados operacionais são simulados e identificados na interface como demonstração. Não representam telemetria de uma rede real. A única integração externa mantida é a IA local via Ollama, que recebe os dados simulados e gera análises reais do modelo.

## Módulos

- **Visão geral:** ativos, disponibilidade, banda, incidentes e gráfico de tráfego de 24 horas.
- **Monitoramento de rede:** interfaces, RX/TX, utilização, erros, latência, perda de pacotes e protocolos representados (SNMP, ICMP, NetFlow e Syslog).
- **Ativos:** inventário com hostname, IP, papel, fabricante/SO, localização, MAC e uptime.
- **Topologia:** mapa lógico ilustrativo com gateway, core, servidores, switch de acesso, Wi-Fi e endpoints.
- **Incidentes:** eventos de disponibilidade, congestionamento, latência, retransmissão e inventário; cada evento pode ser enviado à IA.
- **Segurança:** eventos SOC fictícios para demonstrar triagem e priorização.
- **Relatórios:** SLA semanal, top talkers e exportação CSV.
- **ZENTRA AI:** análise consultiva real pelo Ollama local.
- **Configurações:** transparência sobre os dados simulados e estado da IA.

## Requisitos

- Python 3.11+
- Node.js 20+
- Ollama instalado localmente para utilizar o módulo de IA

## 1. Iniciar o backend (Kali / Linux)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # se ainda não existir
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

A API estará em `http://localhost:8000`; documentação em `http://localhost:8000/docs`.

## 2. Ativar a IA real

Em outro terminal:

```bash
ollama serve
```

E baixe o modelo configurado:

```bash
ollama pull llama3.2:3b
```

O backend usa por padrão `http://127.0.0.1:11434` e `llama3.2:3b`. Ajuste `OLLAMA_URL` e `OLLAMA_MODEL` em `backend/.env` se necessário. Sem Ollama/modelo disponível, o restante do dashboard continua funcionando; somente as análises ficam indisponíveis.

## 3. Iniciar o frontend

Em outro terminal:

```bash
cd frontend
npm install
cp .env.example .env  # se ainda não existir
```

Edite `frontend/.env` se o backend estiver em outra máquina:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Depois execute:

```bash
npm run dev -- --host 0.0.0.0
```

Acesse `http://localhost:5173`.

## 4. Testar endpoints

```bash
curl http://localhost:8000/api/health
curl http://localhost:8000/api/overview
curl http://localhost:8000/api/interfaces
curl http://localhost:8000/api/network/history
curl http://localhost:8000/api/topology
curl http://localhost:8000/api/problems
curl http://localhost:8000/api/security
curl http://localhost:8000/api/reports
curl http://localhost:8000/api/ai/status
```

## Observações importantes

- Não é necessário configurar Zabbix ou Wazuh para a apresentação desta versão.
- Os dados simulados são fixos para manter coerência entre indicadores, tabelas, incidentes e topologia; os horários são relativos à inicialização do backend.
- Os endereços IP e nomes de equipamentos pertencem exclusivamente ao cenário de laboratório fictício.
- A IA analisa o contexto simulado, mas não executa comandos, não altera equipamentos e não confirma causa raiz sem evidências.
- Para transformar a demonstração em monitoramento real, será necessário substituir as fontes simuladas por coletores autorizados (por exemplo, SNMP/ICMP/NetFlow) e validar autenticação, permissões, retenção e segurança operacional.
