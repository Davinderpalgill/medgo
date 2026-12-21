FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Tolerate a script that was zipped or edited on Windows (CRLF line endings).
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh \
 && useradd --create-home --uid 10001 app \
 && mkdir -p /data/media /app/staticfiles \
 && chown -R app:app /data /app/staticfiles
USER app

# Uploaded photos and voice notes live here; mount a volume on it (or use S3, see .env.example).
ENV MEDIA_ROOT=/data/media DJANGO_DEBUG=0
VOLUME /data/media
EXPOSE 8000
ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "medgo.asgi:application"]
