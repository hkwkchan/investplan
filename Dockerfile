FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY .streamlit ./.streamlit
COPY data ./data

RUN mkdir -p /app/data/wikipedia /app/data/chroma_langchain_db \
    && uv sync --locked --extra app --no-dev

EXPOSE 8501

CMD ["/bin/sh", "-c", "exec /app/.venv/bin/streamlit run src/ui/chat.py --server.address=0.0.0.0 --server.port=${PORT:-8501}"]
