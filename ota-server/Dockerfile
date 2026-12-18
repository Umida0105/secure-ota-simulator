FROM python:3.14-alpine

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN addgroup -S -g 10001 ota && adduser -S -D -H -u 10001 -G ota ota

WORKDIR /app
COPY server.py ./

USER 10001:10001
EXPOSE 8080
CMD ["python", "server.py"]
