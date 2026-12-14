FROM python:3.12-slim
LABEL org.opencontainers.image.source="https://github.com/Mustafa-elsherif/splicairn" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.description="Local context retrieval and memory for coding agents" \
      io.modelcontextprotocol.server.name="io.github.Mustafa-elsherif/splicairn"
COPY splicairn-*.whl /tmp/
RUN python -m pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
 && python -m pip install --no-cache-dir /tmp/splicairn-*.whl \
 && useradd --create-home --uid 10001 memory \
 && mkdir -p /state /project && chown memory:memory /state && chmod 700 /state
ENV SPLICAIRN_HOME=/state PYTHONDONTWRITEBYTECODE=1
USER memory
WORKDIR /project
ENTRYPOINT ["splicairn"]
