# Two images from one file: `service` (the API) and `demo` (the page that talks to it).
ARG BASE=python:3.13-slim

FROM ${BASE} AS service
RUN pip install --no-cache-dir uv==0.11.32 && useradd --uid 1000 --create-home app
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy HF_HOME=/app/cache/huggingface HF_HUB_DISABLE_XET=1
# Packages first: they change less often than the code, so rebuilding is quick.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --group service --no-install-project
COPY src ./src
COPY scripts/build_index.py ./scripts/
RUN uv sync --locked --no-default-groups --group service --no-editable \
    && mkdir -p cache results && chown app cache results
USER app
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --start-period=90s --interval=30s --timeout=10s CMD ["python", "-c", \
    "import urllib.request as u; u.build_opener(u.ProxyHandler({})).open('http://127.0.0.1:8000/health', timeout=8)"]
# One worker: the rate limits are counted in its memory.
CMD ["uvicorn", "ragsearch.service.api:start", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM ${BASE} AS demo
RUN useradd --uid 1000 --create-home app
WORKDIR /app
COPY demo/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY demo/app.py ./
USER app
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
