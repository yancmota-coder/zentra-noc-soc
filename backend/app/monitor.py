"""Native ZENTRA monitoring engine: configured-target ICMP checks + local host telemetry."""
from __future__ import annotations
import asyncio, ipaddress, logging, platform, re, shutil, socket, time, uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import psutil

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "zentra.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger(__name__)
MONITOR_INTERVAL_SECONDS = 15


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect():
    import sqlite3
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    with connect() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS hosts (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, technical_name TEXT NOT NULL,
          ip TEXT NOT NULL UNIQUE, role TEXT NOT NULL DEFAULT 'Dispositivo de rede',
          site TEXT NOT NULL DEFAULT 'Não informado', enabled INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL, last_status TEXT NOT NULL DEFAULT 'Unknown',
          last_check TEXT, latency_ms REAL, consecutive_failures INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS checks (
          id INTEGER PRIMARY KEY AUTOINCREMENT, host_id TEXT NOT NULL, checked_at TEXT NOT NULL,
          status TEXT NOT NULL, latency_ms REAL, error TEXT,
          FOREIGN KEY(host_id) REFERENCES hosts(id)
        );
        CREATE INDEX IF NOT EXISTS idx_checks_host_time ON checks(host_id, checked_at);
        CREATE TABLE IF NOT EXISTS interface_samples (
          id INTEGER PRIMARY KEY AUTOINCREMENT, interface TEXT NOT NULL, collected_at TEXT NOT NULL,
          is_up INTEGER NOT NULL, speed_mbps INTEGER NOT NULL, bytes_sent INTEGER NOT NULL,
          bytes_recv INTEGER NOT NULL, rx_mbps REAL NOT NULL, tx_mbps REAL NOT NULL,
          errors INTEGER NOT NULL, ip TEXT, rate_valid INTEGER NOT NULL DEFAULT 0,
          UNIQUE(interface, collected_at)
        );
        CREATE INDEX IF NOT EXISTS idx_interface_samples_time ON interface_samples(collected_at);
        CREATE TABLE IF NOT EXISTS incidents (
          id TEXT PRIMARY KEY, host_id TEXT NOT NULL, title TEXT NOT NULL, severity INTEGER NOT NULL,
          clock INTEGER NOT NULL, acknowledged INTEGER NOT NULL DEFAULT 0,
          source TEXT NOT NULL, asset TEXT NOT NULL, category TEXT NOT NULL,
          description TEXT NOT NULL, recommendation TEXT NOT NULL, resolved_at TEXT
        );
        """)
        interface_columns = {row["name"] for row in db.execute("PRAGMA table_info(interface_samples)")}
        if "rate_valid" not in interface_columns:
            db.execute("ALTER TABLE interface_samples ADD COLUMN rate_valid INTEGER NOT NULL DEFAULT 1")
        count = db.execute("SELECT COUNT(*) FROM hosts").fetchone()[0]
        if count == 0:
            host_id = str(uuid.uuid4())
            db.execute("""INSERT INTO hosts(id,name,technical_name,ip,role,site,created_at)
                          VALUES(?,?,?,?,?,?,?)""",
                       (host_id, "Servidor ZENTRA", platform.node() or "zentra-server", "127.0.0.1",
                        "Servidor de monitoramento", "Local", now_iso()))


def list_hosts():
    with connect() as db:
        rows = db.execute("SELECT * FROM hosts ORDER BY name").fetchall()
    return [dict(r) for r in rows]


def add_host(data: dict[str, Any]):
    ip = ipaddress.ip_address(data["ip"])
    if not (ip.is_private or ip.is_loopback or ip.is_link_local):
        raise ValueError("Por segurança, cadastre apenas IPs privados, locais ou loopback.")
    host_id = str(uuid.uuid4())
    with connect() as db:
        db.execute("""INSERT INTO hosts(id,name,technical_name,ip,role,site,created_at)
                      VALUES(?,?,?,?,?,?,?)""",
                   (host_id, data["name"], data.get("technical_name") or data["name"], str(ip),
                    data.get("role", "Dispositivo de rede"), data.get("site", "Não informado"), now_iso()))
    return next(h for h in list_hosts() if h["id"] == host_id)


def ping_command(ip: str) -> list[str]:
    if platform.system() == "Windows":
        return ["ping", "-n", "1", "-w", "2000", ip]
    return ["ping", "-n", "-c", "1", "-W", "2", ip]


async def ping(ip: str) -> tuple[bool, float | None, str | None]:
    if not shutil.which("ping"):
        return False, None, "Comando ping não encontrado no sistema"
    start = time.perf_counter()
    try:
        proc = await asyncio.create_subprocess_exec(*ping_command(ip), stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE)
        stdout, err = await asyncio.wait_for(proc.communicate(), timeout=4)
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        if proc.returncode == 0:
            output = (stdout + err).decode(errors="ignore")
            match = re.search(r"time[=<]\s*(\d+(?:[.,]\d+)?)\s*ms", output, re.IGNORECASE)
            latency = float(match.group(1).replace(",", ".")) if match else elapsed
            return True, round(latency, 2), None
        message = (stdout + err).decode(errors="ignore").strip()
        return False, None, message[:180] if message else "Sem resposta ICMP"
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        return False, None, "Tempo limite excedido"
    except OSError as exc:
        return False, None, str(exc)[:180]


async def check_host(host: dict[str, Any]):
    # The local server is measured directly; it must not depend on raw-socket ICMP permissions.
    if ipaddress.ip_address(host["ip"]).is_loopback:
        ok, latency, error = True, 0.0, None
    else:
        ok, latency, error = await ping(host["ip"])
    checked = now_iso()
    previous = host["last_status"]
    failures = 0 if ok else int(host["consecutive_failures"]) + 1
    status = "Online" if ok else "Offline"
    with connect() as db:
        db.execute("UPDATE hosts SET last_status=?,last_check=?,latency_ms=?,consecutive_failures=? WHERE id=?",
                   (status, checked, latency, failures, host["id"]))
        db.execute("INSERT INTO checks(host_id,checked_at,status,latency_ms,error) VALUES(?,?,?,?,?)",
                   (host["id"], checked, status, latency, error))
        # Open an incident only after two consecutive failures; resolve automatically on recovery.
        if not ok and failures == 2:
            db.execute("""INSERT INTO incidents(id,host_id,title,severity,clock,source,asset,category,description,recommendation)
                          VALUES(?,?,?,?,?,?,?,?,?,?)""",
                       (f"INC-{uuid.uuid4().hex[:10].upper()}", host["id"],
                        f"Equipamento sem resposta: {host['name']}", 4, int(time.time()), "ZENTRA ICMP",
                        host["technical_name"], "Disponibilidade", f"Duas verificações ICMP consecutivas falharam para {host['ip']}.",
                        "Verificar conectividade, alimentação, VLAN de gerenciamento e disponibilidade do equipamento."))
        if ok and previous == "Offline":
            db.execute("UPDATE incidents SET resolved_at=? WHERE host_id=? AND resolved_at IS NULL", (checked, host["id"]))


async def monitor_loop(stop: asyncio.Event):
    while not stop.is_set():
        cycle_started = time.monotonic()
        try:
            sample_interfaces()
            hosts = [h for h in list_hosts() if h["enabled"]]
            if hosts:
                semaphore = asyncio.Semaphore(20)
                async def limited(h):
                    async with semaphore:
                        await check_host(h)
                results = await asyncio.gather(*(limited(h) for h in hosts), return_exceptions=True)
                for result in results:
                    if isinstance(result, Exception):
                        logger.exception("Falha ao verificar ativo", exc_info=result)
        except Exception:
            logger.exception("Falha no ciclo de monitoramento")
        try:
            remaining = max(0, MONITOR_INTERVAL_SECONDS - (time.monotonic() - cycle_started))
            await asyncio.wait_for(stop.wait(), timeout=remaining)
        except asyncio.TimeoutError:
            pass


def sample_interfaces():
    """Persist real per-interface counters and rates from the local monitoring server."""
    counters = psutil.net_io_counters(pernic=True)
    stats = psutil.net_if_stats()
    addresses = psutil.net_if_addrs()
    collected = now_iso()
    with connect() as db:
        for name, current in counters.items():
            state = stats.get(name)
            previous = db.execute(
                "SELECT collected_at,bytes_sent,bytes_recv FROM interface_samples "
                "WHERE interface=? ORDER BY collected_at DESC LIMIT 1", (name,)
            ).fetchone()
            rx_mbps = tx_mbps = 0.0
            rate_valid = False
            if previous:
                try:
                    seconds = (datetime.fromisoformat(collected) -
                               datetime.fromisoformat(previous["collected_at"])).total_seconds()
                except ValueError:
                    seconds = 0
                if seconds > 0:
                    rx_delta = max(0, current.bytes_recv - previous["bytes_recv"])
                    tx_delta = max(0, current.bytes_sent - previous["bytes_sent"])
                    rx_mbps = round(rx_delta * 8 / seconds / 1_000_000, 4)
                    tx_mbps = round(tx_delta * 8 / seconds / 1_000_000, 4)
                    rate_valid = True
            ip = next((address.address for address in addresses.get(name, [])
                       if address.family == socket.AF_INET), None)
            errors = current.errin + current.errout
            db.execute(
                """INSERT INTO interface_samples
                   (interface,collected_at,is_up,speed_mbps,bytes_sent,bytes_recv,rx_mbps,tx_mbps,errors,ip,rate_valid)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (name, collected, int(bool(state and state.isup)),
                 max(0, state.speed if state and state.speed > 0 else 0),
                 current.bytes_sent, current.bytes_recv, rx_mbps, tx_mbps, errors, ip, int(rate_valid))
            )
        db.execute("DELETE FROM interface_samples WHERE collected_at < ?",
                   ((datetime.now(timezone.utc) - timedelta(days=8)).isoformat(),))


def get_interfaces():
    with connect() as db:
        rows = db.execute("""
          SELECT s.* FROM interface_samples s
          JOIN (SELECT interface,MAX(collected_at) AS collected_at
                FROM interface_samples GROUP BY interface) latest
          ON s.interface=latest.interface AND s.collected_at=latest.collected_at
          ORDER BY s.interface
        """).fetchall()
    items = []
    for row in rows:
        utilization = None
        if row["speed_mbps"] > 0:
            if row["rate_valid"]:
                utilization = round((row["rx_mbps"] + row["tx_mbps"]) /
                                    row["speed_mbps"] * 100, 2)
        items.append({
            "device": platform.node(), "name": row["interface"], "ip": row["ip"] or "—",
            "state": "Up" if row["is_up"] else "Down",
            "rx_mbps": row["rx_mbps"] if row["rate_valid"] else None,
            "tx_mbps": row["tx_mbps"] if row["rate_valid"] else None,
            "utilization": utilization, "speed_mbps": row["speed_mbps"],
            "errors": row["errors"], "vlan": "—", "collected_at": row["collected_at"],
            "source": "local_os_counters", "rate_available": bool(row["rate_valid"])
        })
    return items


def interface_totals():
    items = get_interfaces()
    return {
        "items": items,
        "total": len(items),
        "up": sum(item["state"] == "Up" for item in items),
        "bandwidth_mbps": round(sum((item["rx_mbps"] or 0) + (item["tx_mbps"] or 0)
                                    for item in items), 4)
        if any(item["rate_available"] for item in items) else None,
    }


def host_payload(h: dict[str, Any]):
    return {"id": h["id"], "name": h["name"], "technical_name": h["technical_name"], "ip": h["ip"],
            "status": h["last_status"], "groups": [h["role"]], "role": h["role"], "vendor": "Não identificado",
            "site": h["site"], "uptime": "Disponível no agente local" if ipaddress.ip_address(h["ip"]).is_loopback else "—",
            "mac": "—", "last_check": h["last_check"], "latency_ms": h["latency_ms"],
            "enabled": bool(h["enabled"]), "consecutive_failures": h["consecutive_failures"]}


def get_incidents(active_only=True):
    sql = "SELECT * FROM incidents" + (" WHERE resolved_at IS NULL" if active_only else "") + " ORDER BY clock DESC"
    with connect() as db:
        return [dict(r) for r in db.execute(sql).fetchall()]


def get_history():
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    with connect() as db:
        checks = db.execute("""SELECT substr(checked_at,1,16) AS minute,
          AVG(CASE WHEN status='Online' THEN 1.0 ELSE 0.0 END)*100 AS availability,
          AVG(latency_ms) AS latency FROM checks WHERE checked_at >= ?
          GROUP BY minute ORDER BY minute""", (cutoff,)).fetchall()
        traffic = db.execute("""SELECT substr(collected_at,1,16) AS minute,
          AVG(rx_mbps+tx_mbps) AS bandwidth FROM interface_samples
          WHERE collected_at >= ? AND rate_valid=1 GROUP BY minute ORDER BY minute""",
                                  (cutoff,)).fetchall()
    by_minute = {row["minute"]: row for row in traffic}
    minute_keys = sorted({row["minute"] for row in checks} | set(by_minute))
    check_by_minute = {row["minute"]: row for row in checks}
    return [{
        "time": key[11:16],
        "bandwidth": round(by_minute[key]["bandwidth"] or 0, 4) if key in by_minute else None,
        "latency": round(check_by_minute[key]["latency"] or 0, 2) if key in check_by_minute else None,
        "packet_loss": round(100 - (check_by_minute[key]["availability"] or 0), 2)
                       if key in check_by_minute else None
    } for key in minute_keys]


def get_reports():
    cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    with connect() as db:
        rows = db.execute("""SELECT substr(checked_at,1,10) AS day,
          AVG(CASE WHEN status='Online' THEN 1.0 ELSE 0.0 END)*100 AS availability
          FROM checks WHERE checked_at >= ? GROUP BY day ORDER BY day""", (cutoff,)).fetchall()
        traffic = db.execute("""WITH rates AS (
          SELECT interface,collected_at,rx_mbps+tx_mbps AS total_mbps,rate_valid,
            LAG(collected_at) OVER (PARTITION BY interface ORDER BY collected_at) AS previous_at
          FROM interface_samples
        )
        SELECT interface,
          SUM(total_mbps * (julianday(collected_at)-julianday(previous_at))*86400/8/1000) AS traffic_gb,
          COUNT(*) AS samples FROM rates
        WHERE collected_at >= ? AND previous_at IS NOT NULL AND rate_valid=1
        GROUP BY interface ORDER BY traffic_gb DESC LIMIT 5""", (cutoff,)).fetchall()
    availability_by_day = [{"day": row["day"], "availability": round(row["availability"], 2)}
                           for row in rows]
    # These are interface-level measurements; per-host traffic needs SNMP or flow telemetry.
    top_interfaces = [{
        "interface": row["interface"],
        "traffic_gb": round(row["traffic_gb"] or 0, 4),
        "samples": row["samples"]
    } for row in traffic]
    return {"availability_by_day": availability_by_day, "top_interfaces": top_interfaces}


def local_metrics():
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(Path.home().anchor or str(Path.home()))
    cpu = psutil.cpu_percent(interval=None)
    net = psutil.net_io_counters()
    return {"cpu_percent": cpu, "memory_available_percent": round(100-mem.percent, 1),
            "memory_used_percent": mem.percent, "disk_used_percent": disk.percent,
            "network_bytes_sent": net.bytes_sent, "network_bytes_received": net.bytes_recv,
            "source": "zentra_local_agent", "collected_at": now_iso()}
