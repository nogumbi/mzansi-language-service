# Mzansi Language Service with ctextcore and Java.
#
# Built for linux/amd64 because ctextcore's named entity recogniser loads an
# x86_64 native library. On Apple Silicon this runs under emulation.
#
#   docker build -t mzansi-language-service .
#   docker run -p 8000:8000 -v mzansi-models:/models mzansi-language-service

FROM --platform=linux/amd64 python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# ctextcore needs Java 17 or later.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY mzansi_lang ./mzansi_lang
RUN pip install .

# ctextcore downloads models next to its own package. Keep them in /models so
# a volume can hold them between container restarts, and run as a normal user.
RUN useradd --create-home --uid 1000 app \
    && CORE_DIR="$(python -c 'import ctextcore, os; print(os.path.join(os.path.dirname(ctextcore.__file__), "core"))')" \
    && mkdir -p /models/lib \
    && rm -rf "$CORE_DIR/models" \
    && ln -s /models "$CORE_DIR/models" \
    && chown -R app:app /models
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["python", "-m", "mzansi_lang", "--host", "0.0.0.0", "--port", "8000"]
