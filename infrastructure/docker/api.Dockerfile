FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY pyproject.toml alembic.ini .env.example ./
COPY backend backend
COPY database database
COPY data_engineering data_engineering
COPY machine_learning machine_learning
COPY automation automation
COPY scripts scripts
RUN useradd --uid 10001 app && mkdir -p machine_learning/artifacts data/synthetic data/raw/uploads data/exports && chown -R app machine_learning/artifacts data
USER app
EXPOSE 8100
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8100"]
