# Jeden obraz dla obu środowisk: nie ma w nim żadnej konfiguracji TEST ani PROD.
# Etap 1 instaluje zależności, etap 2 zawiera tylko gotowe venv i kod.
FROM python:3.12-slim AS builder
RUN python -m venv /opt/venv && /opt/venv/bin/pip install -q --upgrade "pip>=26.2"
COPY requirements.txt .
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt \
    && /opt/venv/bin/python -m pip uninstall -y -q pip

FROM python:3.12-slim
ARG APP_VERSION=local
ARG GIT_SHA=local
ENV APP_VERSION=$APP_VERSION GIT_SHA=$GIT_SHA \
    PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# pip nie jest potrzebny w działającym kontenerze (mniej kodu = mniej podatności)
RUN /usr/local/bin/python -m pip uninstall -y -q pip && useradd --uid 1000 --no-create-home appuser
WORKDIR /srv
COPY --from=builder /opt/venv /opt/venv
COPY app ./app
USER 1000
EXPOSE 5000
# jeden proces z wątkami: liczniki Prometheusa są wspólne dla całego poda
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "app:create_app()"]
