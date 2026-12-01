"""Assistente de análise de incidentes do ZENTRA usando Ollama local."""
from typing import Any
import json
import httpx
from .config import settings

class AIError(RuntimeError):
    pass

class OllamaAgent:
    async def status(self) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{settings.ollama_url.rstrip('/')}/api/tags")
                response.raise_for_status()
                models = response.json().get("models", [])
            installed = [m.get("name", "") for m in models]
            ready = any(n == settings.ollama_model or n.startswith(settings.ollama_model + ":") for n in installed)
            return {"available": True, "model": settings.ollama_model, "model_installed": ready,
                    "installed_models": installed, "language": settings.ai_language,
                    "message": "Modelo disponível." if ready else "Ollama disponível; modelo ainda não baixado."}
        except (httpx.HTTPError, ValueError) as exc:
            return {"available": False, "model": settings.ollama_model, "model_installed": False,
                    "installed_models": [], "language": settings.ai_language,
                    "message": f"Não foi possível acessar o Ollama: {exc}"}

    async def analyze(self, incident: dict[str, Any], related_problems: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        state = await self.status()
        if not state["available"]:
            raise AIError(state["message"])
        if not state["model_installed"]:
            raise AIError(f"Modelo {settings.ollama_model} não instalado. Execute: ollama pull {settings.ollama_model}")
        system = (
            "Você é o assistente técnico do ZENTRA NOC/SOC. Responda sempre em português do Brasil. "
            "Analise somente os dados fornecidos; não invente evidências, métricas ou causas confirmadas. "
            "Separe fatos observados de hipóteses. Forneça resumo, severidade percebida, causa provável, "
            "evidências, verificações seguras e plano de mitigação. Se faltarem dados, diga quais. "
            "Nunca solicite senhas ou tokens. Nunca recomende desligar controles de segurança. "
            "Você não executa ações: apenas orienta o operador."
        )
        context = {"incident": incident, "related_active_problems": related_problems or []}
        payload = {"model": settings.ollama_model, "stream": False,
                   "messages": [{"role": "system", "content": system},
                                {"role": "user", "content": "Analise os dados JSON deste incidente e do contexto:\n" + json.dumps(context, ensure_ascii=False)}],
                   "options": {"temperature": 0.2}}
        try:
            async with httpx.AsyncClient(timeout=settings.ai_timeout) as client:
                response = await client.post(f"{settings.ollama_url.rstrip('/')}/api/chat", json=payload)
                response.raise_for_status()
                body = response.json()
            content = body.get("message", {}).get("content", "").strip()
            if not content:
                raise AIError("O modelo respondeu sem conteúdo.")
            return {"analysis": content, "model": settings.ollama_model, "language": settings.ai_language,
                    "source": "ollama_local", "automated_actions": False}
        except httpx.HTTPError as exc:
            raise AIError(f"Falha ao consultar o Ollama: {exc}") from exc

agent = OllamaAgent()
