FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 KATORI_DATA=/data KATORI_FOOD_DIR=/app/data
WORKDIR /src
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn[standard]>=0.30" "pydantic>=2.7" "httpx>=0.27" "pillow>=11" \
      "python-multipart>=0.0.18" tzdata "mcp<2" "pytest>=8" "pytest-xdist>=3"
COPY pyproject.toml README.md LICENSE ./
COPY katori ./katori
COPY tests ./tests
COPY data/*.csv /app/data/
RUN pip install --no-cache-dir --no-deps . \
 && useradd --uid 1000 --create-home katori \
 && mkdir -p /data && chown katori /data
USER katori
EXPOSE 8670
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/api/v1/health' % os.environ.get('KATORI_PORT','8670'))"
CMD ["katori", "serve"]
