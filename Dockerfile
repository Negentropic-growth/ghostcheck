FROM python:3.12-slim

WORKDIR /app
COPY ghostcheck ./ghostcheck
COPY public ./public

ENV HOST=0.0.0.0 PORT=8410 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8410
CMD ["python", "-m", "ghostcheck.server"]
