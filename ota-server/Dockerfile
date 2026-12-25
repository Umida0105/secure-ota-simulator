FROM python:3.15-alpine

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Apply security fixes released after the base image was built.
RUN apk upgrade --no-cache

# pip is not needed at runtime, and it bundles packages with known CVEs.
RUN pip uninstall --yes --root-user-action=ignore pip

RUN addgroup -S -g 10001 ota && adduser -S -D -H -u 10001 -G ota ota

WORKDIR /app
COPY server.py ./

USER 10001:10001
EXPOSE 8080
CMD ["python", "server.py"]
