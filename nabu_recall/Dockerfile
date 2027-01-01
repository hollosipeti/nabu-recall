ARG BUILD_FROM=ghcr.io/home-assistant/amd64-base:3.21
FROM ${BUILD_FROM}
RUN apk add --no-cache python3 py3-pip jq && python3 -m venv /venv
COPY requirements.txt /tmp/requirements.txt
RUN /venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt
COPY agenda_places.py store.py ai.py server.py dashboard.py policy.py shopping_filter.py management.py scope.py encryption.py key_vault.py maintenance.py maintenance_ui.py journal_delete.py journal_delete_ui.py structured_context.py learning_source.py journal_time.py current_facts.py fact_memory.py fact_bridge.py legacy_conversion.py recall_search.py turn_trace.py /app/
COPY run.sh /run.sh
RUN chmod +x /run.sh
CMD ["/run.sh"]
