# ZENTRA NOC — motor nativo v1.0

O ZENTRA deixa de usar o cenário fictício como fonte operacional. Esta versão inclui um motor próprio de verificações ICMP, inventário persistente em SQLite, histórico de verificações, incidentes automáticos e telemetria local do servidor Windows ou Linux.

## O que funciona nesta versão

- Verificação ICMP dos ativos cadastrados a cada 15 segundos (Windows e Linux).
- Cadastro de IPs privados/locais; IP público é recusado por padrão.
- Inventário persistente em SQLite (WAL).
- Histórico de disponibilidade, latência e perda derivada das verificações.
- Incidente automático após duas falhas consecutivas; resolução automática após recuperação.
- Métricas reais do servidor ZENTRA: CPU, memória, disco e contadores por interface com taxas RX/TX, estado e erros.
- Histórico de tráfego local, disponibilidade por dia e consumo estimado por interface.
- Operações de ativos no painel: cadastrar, testar, pausar/retomar e remover; incidentes podem ser reconhecidos.
- API FastAPI e dashboard React próprio.
- Integração opcional com Ollama para analisar os ativos e incidentes reais.
- Nenhum dado fictício é exibido como telemetria operacional.

## Limitações declaradas

As taxas de interface e o tráfego desta versão vêm da máquina que executa o ZENTRA; isso não substitui SNMP em switches/roteadores. Métricas remotas por porta, SNMP, NetFlow/sFlow, descoberta da topologia física e ingestão Syslog/IDS precisam de fontes e credenciais próprias e continuam indicadas como não configuradas. O painel não fabrica esses dados. A IA é consultiva e não executa comandos remotos.

O monitoramento ICMP exige autorização para monitorar os IPs cadastrados e que a rede permita ICMP. No Windows, o ZENTRA usa `ping.exe` com parâmetros nativos; no Linux, usa `iputils-ping`.

## Requisitos

- Windows ou Linux, Python 3.11+, Node.js 20+ e npm.
- `ping.exe` no Windows ou `ping` (iputils-ping) no Linux.
- Ollama é opcional para análises com IA.

## Instalação

### Windows

Na raiz do projeto, execute `install.bat` uma vez e depois `start.bat`. A instalação prepara o ambiente virtual, instala as dependências Python e Node e cria os arquivos `.env` de exemplo.

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

A API ficará em `http://127.0.0.1:8000` e a documentação em `http://127.0.0.1:8000/docs`.
O banco `backend/data/zentra.db` é criado automaticamente e persiste os ativos, verificações e incidentes.

### 2. Frontend

Em outro terminal:

```bash
cd frontend
npm install
```

Crie `frontend/.env` com a URL do backend (para uso local):

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Depois:

```bash
npm run dev -- --host 0.0.0.0
```

Abra `http://localhost:5173`.

### 3. Adicionar dispositivos

No dashboard, abra **Ativos → Adicionar ativo**. Informe nome, IP privado/local, função e unidade. O motor começa a verificar os ativos cadastrados automaticamente. Use **Testar agora** para uma verificação imediata ou pause/retome o ativo no mesmo painel. Não cadastre equipamentos sem autorização.

### Interfaces e relatórios

Em **Monitoramento**, são listadas as interfaces do servidor que executa o ZENTRA, com estado, IP local, contadores de erro e taxas RX/TX calculadas entre coletas. As interfaces sem velocidade informada pelo sistema mostram utilização como indisponível. O histórico é armazenado no SQLite e alimenta os gráficos e relatórios; são necessárias pelo menos duas coletas para calcular taxas.

Esses contadores não mostram as portas de outros dispositivos da rede. Para isso, habilite SNMP nos equipamentos e configure uma integração autorizada antes de esperar dados de switch/roteador.

### 4. IA local (opcional)

```bash
ollama serve
ollama pull llama3.2:3b
```

Por padrão, o backend usa `http://127.0.0.1:11434` e o modelo `llama3.2:3b`. Ajuste as variáveis em `backend/.env` se necessário.

## Endpoints principais

- `GET /api/health`
- `GET /api/overview`
- `GET /api/hosts` / `POST /api/hosts` / `DELETE /api/hosts/{id}`
- `PATCH /api/hosts/{id}` / `POST /api/hosts/{id}/check`
- `GET /api/interfaces`
- `GET /api/hosts/{id}/metrics`
- `GET /api/problems` / `GET /api/incidents`
- `GET /api/network/history`
- `GET /api/topology`
- `GET /api/ai/status` / `GET /api/ai/analysis`

## Segurança e operação

- O cadastro aceita somente IP privado, loopback ou link-local por padrão.
- Não há execução remota de comandos nem correção automática de dispositivos nesta versão.
- Restrinja a porta 8000 à rede administrativa. Antes de expor o painel fora da LAN, implemente autenticação, TLS, autorização por função e gestão de segredos.
- Faça backup periódico de `backend/data/zentra.db`.

## Testes

```bash
cd backend
python -m unittest discover -s tests -v
```
