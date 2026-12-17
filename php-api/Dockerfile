# ── Stage 1: check ── lint and unit-test the PHP code; the build stops if it fails
FROM php:8.3-cli-alpine AS check
WORKDIR /app
COPY . .
RUN for f in public/index.php src/helpers.php tests/run.php; do php -l "$f" || exit 1; done \
 && php tests/run.php

# ── Stage 2: runtime ── Apache + PHP serving only the checked code
FROM php:8.3-apache
RUN a2enmod rewrite headers \
 && echo "ServerName php-api" > /etc/apache2/conf-available/servername.conf \
 && a2enconf servername
COPY --from=check /app/src /var/www/src
COPY --from=check /app/public/ /var/www/html/

ENV ML_URL=http://ml:5000 \
    METRICS_FILE=/var/www/docs/model_metrics.json
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD curl -fsS http://127.0.0.1/api/ping || exit 1
