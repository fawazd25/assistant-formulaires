# Image de l'API (séance 7). Ollama reste sur le Mac, qui a la puce graphique :
# le conteneur l'appelle par OLLAMA_HOST.
#
#   docker build -t assistant-formulaires .
#   docker run --rm -p 127.0.0.1:5050:5050 -v assistant-journaux:/journaux assistant-formulaires
#
# Le journal va dans le volume nommé assistant-journaux, qui survit au conteneur :
#   docker run --rm -v assistant-journaux:/journaux python:3.12-slim cat /journaux/journal_api.log
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OLLAMA_HOST=http://host.docker.internal:11434 \
    API_JOURNAL=/journaux/journal_api.log

WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

# Seulement ce que l'API utilise : ni données, ni cache, ni résultats
COPY api.py .
COPY assistant/ assistant/
COPY formulaires/ formulaires/

# Utilisateur sans droits ; /journaux reçoit le journal (à monter en volume pour le garder)
RUN useradd --create-home api && mkdir /journaux && chown api /journaux
USER api

EXPOSE 5050
# 0.0.0.0 dans le conteneur, pour que Docker puisse rediriger le port ; c'est
# « -p 127.0.0.1:5050:5050 » qui garde l'API accessible depuis le Mac seulement.
CMD ["gunicorn", "--bind", "0.0.0.0:5050", "--workers", "2", "--timeout", "120", "api:application()"]
