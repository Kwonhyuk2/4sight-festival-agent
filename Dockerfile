FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FOURSIGHT_DATA_DIR=/var/lib/foursight

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY foursight ./foursight
RUN python -m pip install --no-cache-dir . && \
    useradd --create-home --uid 10001 foursight && \
    mkdir -p /var/lib/foursight && chown -R foursight:foursight /var/lib/foursight

USER foursight
VOLUME ["/var/lib/foursight"]
EXPOSE 8784
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8784/api/health', timeout=3)"
CMD ["foursight", "--host", "0.0.0.0", "--port", "8784", "--seed", "--schedule"]
