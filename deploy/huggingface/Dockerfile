# syntax=docker/dockerfile:1
FROM python:3.10-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.24 /uv /bin/uv

ENV UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --extra review_web --no-install-project
COPY src ./src
RUN uv sync --locked --extra review_web --no-editable

RUN useradd --create-home --uid 1000 reviewer
COPY serve.py storage_probe.py ./
USER reviewer
EXPOSE 7860
CMD ["/app/.venv/bin/python", "/app/serve.py"]
