"""ZENTRA NOC API - ambiente de demonstração com telemetria de rede simulada.

Todos os dados operacionais deste ambiente são explicitamente fictícios. A única
integração externa mantida é o motor de IA local Ollama, que analisa os incidentes
simulados apresentados pela plataforma.
"""
from datetime import datetime, timezone, timedelta
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .ai_agent import agent as ai_agent, AIError

app = FastAPI(
    title="ZENTRA NOC API",
    description="Plataforma demonstrativa de monitoramento de redes. Telemetria simulada; IA local real via Ollama.",
    version="0.5.1-demo",
)
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["*"])

NOW = datetime.now(timezone.utc)
def stamp(minutes: int = 0) -> int:
    return int((NOW - timedelta(minutes=minutes)).timestamp())

HOSTS = [
    {"id":"1001","name":"Gateway Principal","technical_name":"gw-fw-01","ip":"192.168.10.1","status":"Online","groups":["Infraestrutura","Borda"],"role":"Firewall / Gateway","vendor":"OPNsense (simulado)","site":"Matriz - Fortaleza","uptime":"28d 06h 42m","mac":"00:1A:2B:3C:4D:01"},
    {"id":"1002","name":"Switch Core","technical_name":"sw-core-01","ip":"192.168.10.2","status":"Online","groups":["Infraestrutura","Switching"],"role":"Switch L3","vendor":"Cisco Catalyst (simulado)","site":"Matriz - Fortaleza","uptime":"41d 13h 08m","mac":"00:1A:2B:3C:4D:02"},
    {"id":"1003","name":"Servidor DNS/DHCP","technical_name":"srv-net-01","ip":"192.168.10.10","status":"Online","groups":["Servidores","Serviços de rede"],"role":"DNS / DHCP","vendor":"Ubuntu Server (simulado)","site":"Matriz - Fortaleza","uptime":"19d 02h 11m","mac":"00:1A:2B:3C:4D:03"},
    {"id":"1004","name":"Access Point Administrativo","technical_name":"ap-adm-01","ip":"192.168.20.2","status":"Online","groups":["Wireless","Acesso"],"role":"Access Point","vendor":"Ubiquiti (simulado)","site":"Matriz - Fortaleza","uptime":"12d 18h 30m","mac":"00:1A:2B:3C:4D:04"},
    {"id":"1005","name":"Switch de Acesso A","technical_name":"sw-acesso-01","ip":"192.168.20.3","status":"Online","groups":["Switching","Acesso"],"role":"Switch L2","vendor":"TP-Link Omada (simulado)","site":"Matriz - Fortaleza","uptime":"31d 04h 19m","mac":"00:1A:2B:3C:4D:05"},
    {"id":"1006","name":"Servidor de Arquivos","technical_name":"srv-file-01","ip":"192.168.30.10","status":"Online","groups":["Servidores","Infraestrutura"],"role":"File Server","vendor":"Debian (simulado)","site":"Matriz - Fortaleza","uptime":"23d 09h 51m","mac":"00:1A:2B:3C:4D:06"},
    {"id":"1007","name":"Access Point Comercial","technical_name":"ap-com-01","ip":"192.168.20.4","status":"Offline","groups":["Wireless","Acesso"],"role":"Access Point","vendor":"Ubiquiti (simulado)","site":"Matriz - Fortaleza","uptime":"—","mac":"00:1A:2B:3C:4D:07"},
    {"id":"1008","name":"Servidor de Monitoramento","technical_name":"srv-mon-01","ip":"192.168.10.20","status":"Online","groups":["Monitoramento","Servidores"],"role":"NMS / Syslog","vendor":"Kali Linux (simulado)","site":"Matriz - Fortaleza","uptime":"08d 17h 02m","mac":"00:1A:2B:3C:4D:08"},
    {"id":"1009","name":"Notebook Financeiro 01","technical_name":"pc-fin-01","ip":"192.168.40.21","status":"Online","groups":["Estações","Financeiro"],"role":"Endpoint","vendor":"Linux Mint (simulado)","site":"Matriz - Fortaleza","uptime":"03d 05h 12m","mac":"00:1A:2B:3C:4D:09"},
    {"id":"1010","name":"Notebook RH 01","technical_name":"pc-rh-01","ip":"192.168.40.22","status":"Online","groups":["Estações","RH"],"role":"Endpoint","vendor":"Ubuntu Desktop (simulado)","site":"Matriz - Fortaleza","uptime":"02d 11h 44m","mac":"00:1A:2B:3C:4D:10"},
    {"id":"1011","name":"Impressora de Rede","technical_name":"prt-adm-01","ip":"192.168.20.50","status":"Online","groups":["Periféricos","Acesso"],"role":"Impressora","vendor":"HP (simulado)","site":"Matriz - Fortaleza","uptime":"15d 01h 02m","mac":"00:1A:2B:3C:4D:11"},
    {"id":"1012","name":"Link WAN Secundário","technical_name":"wan-backup-01","ip":"10.255.0.2","status":"Online","groups":["WAN","Conectividade"],"role":"Roteador WAN","vendor":"MikroTik (simulado)","site":"Operadora - Fortaleza","uptime":"06d 20h 10m","mac":"00:1A:2B:3C:4D:12"},
]

PROBLEMS = [
 {"id":"EVT-2026-0418","title":"Perda de pacotes acima do limite no link WAN principal","severity":5,"clock":stamp(4),"acknowledged":False,"source":"NMS","asset":"gw-fw-01","category":"WAN","description":"Perda média simulada de 8,4% durante cinco minutos no circuito principal.","recommendation":"Verificar métricas da interface WAN, latência até o próximo salto e estabilidade do circuito."},
 {"id":"EVT-2026-0417","title":"Access Point Comercial sem resposta ao ICMP","severity":4,"clock":stamp(13),"acknowledged":True,"source":"ICMP Probe","asset":"ap-com-01","category":"Wireless","description":"Três verificações consecutivas sem resposta do equipamento.","recommendation":"Validar alimentação PoE, associação ao switch e conectividade da VLAN de gerenciamento."},
 {"id":"EVT-2026-0416","title":"Utilização de banda acima de 85% no uplink do core","severity":3,"clock":stamp(27),"acknowledged":False,"source":"SNMP","asset":"sw-core-01","category":"Banda","description":"Pico de 91% de utilização no uplink durante horário comercial.","recommendation":"Identificar interfaces com maior volume e avaliar QoS ou capacidade do enlace."},
 {"id":"EVT-2026-0415","title":"Aumento de latência no segmento administrativo","severity":3,"clock":stamp(48),"acknowledged":True,"source":"Latency Probe","asset":"192.168.20.0/24","category":"LAN","description":"Latência média simulada de 38 ms, acima do baseline de 8 ms.","recommendation":"Comparar latência por salto e verificar erros ou descartes nas portas de acesso."},
 {"id":"EVT-2026-0414","title":"Taxa de retransmissão TCP elevada no servidor de arquivos","severity":2,"clock":stamp(76),"acknowledged":False,"source":"Flow Analytics","asset":"srv-file-01","category":"TCP","description":"Retransmissões TCP em 3,2% dos fluxos observados.","recommendation":"Investigar congestionamento, duplex, erros físicos e qualidade do caminho de rede."},
 {"id":"EVT-2026-0413","title":"Novo dispositivo identificado na VLAN de usuários","severity":2,"clock":stamp(112),"acknowledged":True,"source":"ARP Watch","asset":"192.168.40.77","category":"Inventário","description":"Endereço MAC ainda não associado ao inventário simulado.","recommendation":"Confirmar autorização do dispositivo e atualizar o inventário de ativos."},
]

INTERFACES = [
 {"device":"gw-fw-01","name":"WAN1 / ether1","ip":"203.0.113.10","state":"UP","rx_mbps":82.4,"tx_mbps":31.8,"utilization":84,"errors":12,"vlan":"WAN","speed":"1 Gbps"},
 {"device":"gw-fw-01","name":"LAN / bridge0","ip":"192.168.10.1","state":"UP","rx_mbps":112.8,"tx_mbps":94.2,"utilization":62,"errors":0,"vlan":"TRUNK","speed":"1 Gbps"},
 {"device":"sw-core-01","name":"Gi0/1 - Uplink Gateway","ip":"192.168.10.2","state":"UP","rx_mbps":144.2,"tx_mbps":128.6,"utilization":91,"errors":4,"vlan":"TRUNK","speed":"1 Gbps"},
 {"device":"sw-core-01","name":"Gi0/2 - Servidores","ip":"192.168.10.2","state":"UP","rx_mbps":48.7,"tx_mbps":56.1,"utilization":38,"errors":0,"vlan":"10","speed":"1 Gbps"},
 {"device":"sw-acesso-01","name":"Gi0/1 - Core","ip":"192.168.20.3","state":"UP","rx_mbps":61.3,"tx_mbps":42.5,"utilization":44,"errors":1,"vlan":"TRUNK","speed":"1 Gbps"},
 {"device":"ap-adm-01","name":"WLAN0","ip":"192.168.20.2","state":"UP","rx_mbps":18.6,"tx_mbps":9.4,"utilization":27,"errors":0,"vlan":"20","speed":"866 Mbps"},
 {"device":"ap-com-01","name":"WLAN0","ip":"192.168.20.4","state":"DOWN","rx_mbps":0,"tx_mbps":0,"utilization":0,"errors":0,"vlan":"20","speed":"866 Mbps"},
 {"device":"wan-backup-01","name":"ether1 / Backup WAN","ip":"10.255.0.2","state":"UP","rx_mbps":12.1,"tx_mbps":8.7,"utilization":13,"errors":0,"vlan":"WAN-BKP","speed":"300 Mbps"},
]

HISTORY = [
 {"time":f"{h:02d}:00","bandwidth":v,"latency":l,"packet_loss":p}
 for h,v,l,p in [(0,22,7,0.1),(2,18,7,0.1),(4,16,6,0),(6,24,8,0.1),(8,68,13,0.4),(10,82,18,0.8),(12,94,31,2.1),(14,88,27,1.4),(16,76,19,0.6),(18,61,14,0.3),(20,39,10,0.1),(22,28,8,0.1)]
]

TOPOLOGY_NODES = [{"id":h["id"],"name":h["name"],"ip":h["ip"],"type":h["role"],"status":h["status"]} for h in HOSTS]
TOPOLOGY_EDGES = [
 {"source":"1001","target":"1002","label":"1 Gbps / TRUNK"}, {"source":"1002","target":"1003","label":"VLAN 10"},
 {"source":"1002","target":"1005","label":"1 Gbps / TRUNK"}, {"source":"1005","target":"1004","label":"VLAN 20"},
 {"source":"1005","target":"1007","label":"VLAN 20"}, {"source":"1002","target":"1006","label":"VLAN 30"},
 {"source":"1002","target":"1008","label":"VLAN 10"}, {"source":"1005","target":"1009","label":"VLAN 40"},
 {"source":"1005","target":"1010","label":"VLAN 40"}, {"source":"1005","target":"1011","label":"VLAN 20"},
 {"source":"1001","target":"1012","label":"WAN BACKUP"},
]

SECURITY_EVENTS = [
 {"id":"SOC-8801","time":stamp(8),"severity":"Alta","title":"Múltiplas tentativas de conexão bloqueadas","source_ip":"198.51.100.24","destination":"192.168.10.1:22","status":"Bloqueado","category":"Firewall","detail":"Padrão de tentativas repetidas detectado no perímetro (evento fictício)."},
 {"id":"SOC-8800","time":stamp(32),"severity":"Média","title":"Varredura de portas identificada na rede de laboratório","source_ip":"192.168.40.77","destination":"192.168.10.0/24","status":"Em análise","category":"Network IDS","detail":"Comportamento de descoberta de serviços observado na simulação."},
 {"id":"SOC-8799","time":stamp(65),"severity":"Baixa","title":"Alteração de endereço MAC em porta de acesso","source_ip":"00:1A:2B:3C:4D:77","destination":"sw-acesso-01 Gi0/8","status":"Resolvido","category":"Switching","detail":"Novo MAC detectado em porta de usuário; inventário ainda não atualizado."},
 {"id":"SOC-8798","time":stamp(103),"severity":"Média","title":"Consulta DNS para domínio classificado como suspeito","source_ip":"192.168.40.21","destination":"srv-net-01:53","status":"Bloqueado","category":"DNS","detail":"Consulta retida pela política DNS fictícia do cenário."},
]

@app.get("/")
async def root(): return {"name":"ZENTRA NOC API","version":"0.5.1-demo","docs":"/docs","demo_mode":True}

@app.get("/api/health")
async def health():
    ai = await ai_agent.status()
    return {"api":"online","mode":"demo","demo_mode":True,"network_data":"simulated","ai":"online" if ai.get("available") and ai.get("model_installed") else "unavailable","ai_message":ai.get("message"),"timestamp":datetime.now(timezone.utc).isoformat()}

@app.get("/api/overview")
async def overview():
    online=sum(h["status"]=="Online" for h in HOSTS)
    return {"total_hosts":len(HOSTS),"enabled_hosts":len(HOSTS),"online_hosts":online,"offline_or_unknown_hosts":len(HOSTS)-online,
      "active_problems":len(PROBLEMS),"critical_problems":sum(p["severity"]>=4 for p in PROBLEMS),"availability_percent":round(online/len(HOSTS)*100,1),
      "bandwidth_mbps":82.4,"latency_ms":18.6,"packet_loss_percent":0.8,"interfaces_up":sum(i["state"]=="UP" for i in INTERFACES),
      "interfaces_total":len(INTERFACES),"source":"simulated","collected_at":datetime.now(timezone.utc).isoformat()}

@app.get("/api/hosts")
async def hosts(): return HOSTS

@app.get("/api/hosts/{hostid}/metrics")
async def host_metrics(hostid: str):
    host=next((h for h in HOSTS if h["id"]==hostid),None)
    if not host: raise HTTPException(404,"Ativo não encontrado")
    seed=int(hostid)
    return {"hostid":hostid,"cpu_percent":round(18+(seed%7)*6.3,1),"memory_available_percent":round(72-(seed%5)*4.1,1),
      "disk_used_percent":round(41+(seed%6)*5.2,1),"interfaces":[i for i in INTERFACES if i["device"]==host["technical_name"]],"source":"simulated"}

@app.get("/api/interfaces")
async def interfaces(): return {"items":INTERFACES,"total":len(INTERFACES),"up":sum(i["state"]=="UP" for i in INTERFACES),"source":"simulated"}

@app.get("/api/network/history")
async def network_history(): return {"items":HISTORY,"source":"simulated","period":"24h"}

@app.get("/api/problems")
async def problems(): return PROBLEMS

@app.get("/api/incidents")
async def incidents(): return PROBLEMS

@app.get("/api/security")
async def security():
    return {"connected":True,"status":"demo","message":"Painel SOC preenchido com eventos fictícios para apresentação. Não representa detecções reais.","events":SECURITY_EVENTS,"total":len(SECURITY_EVENTS),"source":"simulated"}

@app.get("/api/topology")
async def topology(): return {"nodes":TOPOLOGY_NODES,"edges":TOPOLOGY_EDGES,"message":"Topologia lógica ilustrativa da empresa simulada.","source":"simulated"}

@app.get("/api/reports/summary")
async def report_summary():
    o=await overview()
    return {"hosts_total":o["total_hosts"],"problems_active":o["active_problems"],"critical_problems":o["critical_problems"],"availability_percent":o["availability_percent"],"bandwidth_mbps":o["bandwidth_mbps"],"latency_ms":o["latency_ms"],"source":"simulated","generated_at":datetime.now(timezone.utc).isoformat()}

@app.get("/api/reports")
async def reports():
    return {"summary":await report_summary(),"availability_by_day":[{"day":d,"availability":v} for d,v in [("Seg",99.91),("Ter",99.94),("Qua",99.82),("Qui",99.96),("Sex",99.88),("Sáb",99.98),("Dom",99.97)]],"top_talkers":[{"host":"srv-file-01","traffic_gb":184.2},{"host":"pc-fin-01","traffic_gb":72.8},{"host":"srv-mon-01","traffic_gb":51.4},{"host":"ap-adm-01","traffic_gb":38.6}],"source":"simulated"}

@app.get("/api/settings")
async def get_settings():
    return {"environment":"demo","demo_mode":True,"data_policy":"Todos os dados operacionais são simulados. Apenas a IA é uma integração real.","integrations":{"network_monitoring":{"configured":True,"mode":"simulated","protocols":["SNMP","ICMP","NetFlow (simulados)"]},"security":{"configured":True,"mode":"simulated"},"ai":{"provider":"Ollama local","configured":True,"mode":"real"}}}

@app.get("/api/ai/status")
async def ai_status(): return await ai_agent.status()

@app.get("/api/ai/analysis")
async def ai_analysis():
    try: return await ai_agent.analyze({"scope":"network_operations_center","count":len(PROBLEMS),"note":"Dados de rede simulados para demonstração"},PROBLEMS[:30])
    except AIError as exc: raise HTTPException(status_code=503,detail=str(exc)) from exc

@app.post("/api/ai/analyze/{eventid}")
async def ai_analyze_event(eventid: str):
    incident=next((p for p in PROBLEMS if p["id"]==eventid),None)
    if not incident: raise HTTPException(404,"Incidente não encontrado")
    try: return await ai_agent.analyze(incident,[p for p in PROBLEMS if p["id"]!=eventid][:20])
    except AIError as exc: raise HTTPException(status_code=503,detail=str(exc)) from exc
