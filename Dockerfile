# Build with the distribution directory as context: docker build -f Dockerfile dist
FROM python:3.13-slim

COPY *.whl /tmp/
RUN set -eu; set -- /tmp/litecli-*.whl; test "$#" -eq 1; \
    python -m pip install --no-cache-dir "${1}[sqlcipher]" && rm "$1"

ENV HOME=/tmp
WORKDIR /data
USER 1000:1000
ENTRYPOINT ["litecli"]
