FROM ghcr.io/home-assistant/base:3.22
RUN apk add --no-cache python3 py3-pip jq && python3 -m venv /venv
COPY requirements.txt /tmp/requirements.txt
RUN /venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt
COPY semantic_dialogue.py intent_plan.py performance.py store.py ai.py server.py dashboard.py policy.py shopping_filter.py management.py encryption.py maintenance.py maintenance_ui.py journal_delete.py journal_delete_ui.py structured_context.py learning_source.py journal_time.py journal_evidence.py current_facts.py proactive_ui.py proactive_config_channel.py proactive_config_ui.py proactive_tasks_ui.py /app/
COPY run.sh /run.sh
RUN chmod +x /run.sh
CMD ["/run.sh"]
