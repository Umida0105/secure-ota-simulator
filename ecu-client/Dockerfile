FROM python:3.15-alpine

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Apply security fixes released after the base image was built.
RUN apk upgrade --no-cache

RUN addgroup -S -g 10001 ecu && adduser -S -D -H -u 10001 -G ecu ecu

WORKDIR /app
COPY requirements.txt ./
# pip is not needed at runtime, and it bundles packages with known CVEs.
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r requirements.txt \
    && pip uninstall --yes --root-user-action=ignore pip

COPY ecu_client ./ecu_client

# Group-writable so that the container can run with any user ID in group 10001.
RUN install -d -o ecu -g ecu -m 0770 /var/lib/ecu

USER 10001:10001
CMD ["python", "-m", "ecu_client"]
