"""ZENTRA native NOC API. Real monitoring of explicitly configured targets."""
import asyncio, ipaddress, time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .config import settings
from .ai_agent import agent as ai_agent, AIError
from . import monitor

stop_event = asyncio.Event()
monitor_task: asyncio.Task | None = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global monitor_task
    monitor.init_db()
    stop_event.clear()
    monitor_task = asyncio.create_task(monitor.monitor_loop(stop_event))
    yield
    stop_event.set()
    if monitor_task:
        await monitor_task

app = FastAPI(title="ZENTRA NOC API", description="Monitoramento nativo de ativos configurados via ICMP e telemetria local.", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=False, allow_methods=["GET","POST","PATCH","DELETE"], allow_headers=["*"])

class HostCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    ip: str
    technical_name: str | None = Field(default=None, max_length=80)
    role: str = Field(default="Dispositivo de rede", max_length=80)
    site: str = Field(default="Não informado", max_length=100)

class HostUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    technical_name: str | None = Field(default=None, max_length=80)
    role: str | None = Field(default=None, max_length=80)
    site: str | None = Field(default=None, max_length=100)
    enabled: bool | None = None

@app.get("/")
async def root(): return {"name":"ZENTRA NOC API", "version":"1.0.0", "docs":"/docs", "mode":"real"}

@app.get("/api/health")
async def health():
    ai = await ai_agent.status()
    return {"api":"online", "mode":"real", "demo_mode":False, "network_data":"live_icmp_local_interfaces_and_metrics",
            "monitor":"online" if monitor_task and not monitor_task.done() else "offline",
            "ai":"online" if ai.get("available") and ai.get("model_installed") else "unavailable",
            "ai_message":ai.get("message"), "timestamp":datetime.now(timezone.utc).isoformat()}

@app.get("/api/overview")
async def overview():
    hosts = monitor.list_hosts()
    enabled_hosts = [host for host in hosts if host["enabled"]]
    checked_hosts = [host for host in enabled_hosts if host["last_check"]]
    online = sum(host["last_status"] == "Online" for host in enabled_hosts)
    incidents=monitor.get_incidents(); local=monitor.local_metrics()
    interfaces=monitor.interface_totals()
    latencies=[host["latency_ms"] for host in checked_hosts
              if host["last_status"] == "Online" and host["latency_ms"] is not None]
    return {"total_hosts":len(hosts),"enabled_hosts":len(enabled_hosts),"online_hosts":online,
      "offline_or_unknown_hosts":len(enabled_hosts)-online,"active_problems":len(incidents),"critical_problems":sum(i["severity"]>=4 for i in incidents),
      "availability_percent":round(online/len(checked_hosts)*100,1) if checked_hosts else 0,
      "bandwidth_mbps":interfaces["bandwidth_mbps"],
      "latency_ms":round(sum(latencies)/len(latencies),2) if latencies else 0,
      "packet_loss_percent":round((len(checked_hosts)-online)/len(checked_hosts)*100,2) if checked_hosts else 0,
      "interfaces_up":interfaces["up"],"interfaces_total":interfaces["total"],"source":"live","collected_at":datetime.now(timezone.utc).isoformat(),"local_cpu_percent":local["cpu_percent"],
      "local_memory_percent":local["memory_used_percent"],"local_disk_percent":local["disk_used_percent"]}

@app.get("/api/hosts")
async def hosts(): return [monitor.host_payload(h) for h in monitor.list_hosts()]

@app.post("/api/hosts", status_code=201)
async def create_host(payload: HostCreate):
    try:
        ipaddress.ip_address(payload.ip)
        return monitor.host_payload(monitor.add_host(payload.model_dump()))
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc): raise HTTPException(409,"Este IP já está cadastrado.") from exc
        raise

@app.patch("/api/hosts/{host_id}")
async def update_host(host_id: str, payload: HostUpdate):
    updates = {key: value for key, value in payload.model_dump(exclude_unset=True).items()
               if value is not None}
    if not updates:
        raise HTTPException(400, "Informe ao menos um campo para atualizar.")
    with monitor.connect() as db:
        row = db.execute("SELECT id FROM hosts WHERE id=?", (host_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Ativo não encontrado")
        columns = ", ".join(f"{key}=?" for key in updates)
        db.execute(f"UPDATE hosts SET {columns} WHERE id=?",
                   (*[int(value) if key == "enabled" else value
                     for key, value in updates.items()], host_id))
    host = next(h for h in monitor.list_hosts() if h["id"] == host_id)
    return monitor.host_payload(host)

@app.post("/api/hosts/{host_id}/check")
async def check_host(host_id: str):
    host = next((h for h in monitor.list_hosts() if h["id"] == host_id), None)
    if not host:
        raise HTTPException(404, "Ativo não encontrado")
    await monitor.check_host(host)
    return monitor.host_payload(next(h for h in monitor.list_hosts() if h["id"] == host_id))

@app.delete("/api/hosts/{host_id}")
async def delete_host(host_id: str):
    with monitor.connect() as db:
        row=db.execute("SELECT id FROM hosts WHERE id=?",(host_id,)).fetchone()
        if not row: raise HTTPException(404,"Ativo não encontrado")
        db.execute("DELETE FROM incidents WHERE host_id=?",(host_id,)); db.execute("DELETE FROM checks WHERE host_id=?",(host_id,)); db.execute("DELETE FROM hosts WHERE id=?",(host_id,))
    return {"deleted":host_id}

@app.get("/api/hosts/{hostid}/metrics")
async def host_metrics(hostid: str):
    host=next((h for h in monitor.list_hosts() if h["id"]==hostid),None)
    if not host: raise HTTPException(404,"Ativo não encontrado")
    if ipaddress.ip_address(host["ip"]).is_loopback: return {"hostid":hostid,**monitor.local_metrics()}
    return {"hostid":hostid,"status":host["last_status"],"latency_ms":host["latency_ms"],"last_check":host["last_check"],"source":"icmp"}

@app.get("/api/interfaces")
async def interfaces():
    result = monitor.interface_totals()
    return {**result, "source":"local_os_counters",
            "message":"Interfaces e contadores reais do servidor ZENTRA. Interfaces de roteadores e switches exigem SNMP."}

@app.get("/api/network/history")
async def network_history(): return {"items":monitor.get_history(),"source":"live_checks","period":"24h"}

@app.get("/api/problems")
async def problems(): return monitor.get_incidents()
@app.get("/api/incidents")
async def incidents(): return monitor.get_incidents(active_only=False)

@app.post("/api/incidents/{incident_id}/acknowledge")
async def acknowledge(incident_id: str):
    with monitor.connect() as db:
        cur=db.execute("UPDATE incidents SET acknowledged=1 WHERE id=?",(incident_id,))
        if not cur.rowcount: raise HTTPException(404,"Incidente não encontrado")
    return {"id":incident_id,"acknowledged":True}

@app.get("/api/security")
async def security(): return {"connected":False,"status":"not_configured","message":"Nenhuma fonte de logs de segurança foi configurada. O ZENTRA não inventa eventos SOC.","events":[],"total":0,"source":"none"}

@app.get("/api/topology")
async def topology():
    hosts=monitor.list_hosts()
    return {"nodes":[{"id":h["id"],"name":h["name"],"ip":h["ip"],"type":h["role"],"status":h["last_status"],"enabled":bool(h["enabled"]),"latency_ms":h["latency_ms"],"last_check":h["last_check"]} for h in hosts],"edges":[],"message":"Inventário real dos ativos cadastrados. Conexões físicas ainda não foram descobertas.","source":"live_inventory"}

@app.get("/api/reports/summary")
async def report_summary():
    o=await overview()
    return {"hosts_total":o["total_hosts"],"problems_active":o["active_problems"],"critical_problems":o["critical_problems"],"availability_percent":o["availability_percent"],"bandwidth_mbps":o["bandwidth_mbps"],"latency_ms":o["latency_ms"],"source":"live","generated_at":datetime.now(timezone.utc).isoformat()}
@app.get("/api/reports")
async def reports():
    summary=await report_summary()
    collected=monitor.get_reports()
    return {"summary":summary,**collected,"source":"live"}

@app.get("/api/settings")
async def get_settings():
    return {"environment":"production-like","demo_mode":False,"data_policy":"Dados operacionais vêm das verificações ICMP reais dos ativos cadastrados, dos contadores das interfaces locais do servidor e das métricas locais. Métricas não coletadas são exibidas como indisponíveis, nunca simuladas.",
      "monitor_interval_seconds":monitor.MONITOR_INTERVAL_SECONDS,"database":"SQLite (WAL)","integrations":{"network_monitoring":{"configured":True,"mode":"icmp_and_local_interface_counters","protocols":["ICMP","Local interface counters","Local system metrics"]},"snmp":{"configured":False,"mode":"not_configured"},"security":{"configured":False,"mode":"not_configured"},"ai":{"provider":"Ollama local","configured":True,"mode":"optional"}}}

@app.get("/api/ai/status")
async def ai_status(): return await ai_agent.status()
@app.get("/api/ai/analysis")
async def ai_analysis():
    try:
        hosts=monitor.list_hosts(); incidents=monitor.get_incidents()
        context={"scope":"live_network_operations_center","hosts":hosts,
                 "interfaces":monitor.get_interfaces(),"history":monitor.get_history(),
                 "local_metrics":monitor.local_metrics(),"source":"live"}
        return await ai_agent.analyze(context,incidents)
    except AIError as exc: raise HTTPException(503,detail=str(exc)) from exc
@app.post("/api/ai/analyze/{eventid}")
async def ai_analyze_event(eventid: str):
    incident=next((p for p in monitor.get_incidents(active_only=False) if p["id"]==eventid),None)
    if not incident: raise HTTPException(404,"Incidente não encontrado")
    try: return await ai_agent.analyze(incident,monitor.get_incidents())
    except AIError as exc: raise HTTPException(503,detail=str(exc)) from exc
