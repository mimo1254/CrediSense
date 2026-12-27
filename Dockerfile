FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    DATABASE_URL=sqlite:////app/db/credisense.db
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY scripts/seed_demo.py ./scripts/

# Le modèle est entraîné à la construction (données synthétiques), jamais copié du poste.
RUN python -m app.ml.train \
    && useradd --create-home app && mkdir db && chown app db

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --start-interval=5s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
