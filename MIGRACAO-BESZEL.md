# Nota de versão — Beszel / integrações anteriores

Este documento pertence ao planejamento da versão anterior e **não descreve a arquitetura ativa do pacote de demonstração**.

Na versão atual (`0.5.1-demo`), o backend não consulta Beszel nem Zabbix. O inventário, métricas, interfaces, eventos, topologia e relatórios são gerados por dados simulados locais. A única integração externa mantida é o Ollama local, utilizado pelo módulo ZENTRA AI.

Para executar a demonstração, siga o `README.md` atualizado. Não configure credenciais Zabbix/Beszel/Wazuh para esta versão.

Uma futura versão de monitoramento real deverá implementar e validar um adaptador autorizado de coleta (SNMP/ICMP/NetFlow ou API do monitor), sem misturar dados simulados com telemetria real.
