FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY krealty ./krealty
RUN pip install --no-cache-dir .
ENTRYPOINT ["korea-realty-mcp"]
