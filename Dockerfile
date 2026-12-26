FROM node:22-slim AS web
WORKDIR /w/web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
COPY samples/ /w/samples/
ENV VITE_API_BASE=""
RUN npm run build

# The translations in other languages are compiled here; the server gets only the programs and what runs them.
FROM ubuntu:24.04 AS langs
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    python3 openjdk-21-jdk-headless golang-go rustc gcc g++ libc6-dev dotnet-sdk-10.0 ca-certificates
COPY --from=web /usr/local/bin/node /usr/local/bin/node
WORKDIR /w
COPY runner/__init__.py runner/paths.py runner/languages.py ./runner/
COPY translations/ ./translations/
RUN python3 -m runner.languages && rm -rf build/lang/home

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends gnucobol3 gcc g++ libc6-dev && rm -rf /var/lib/apt/lists/* \
    && cobc --version | head -n 1 | grep -F "3.1.2"
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=web /w/web/dist ./web/dist
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY --from=eclipse-temurin:21-jdk /opt/java/openjdk /opt/java
COPY --from=mcr.microsoft.com/dotnet/runtime:10.0 /usr/share/dotnet /usr/share/dotnet
ENV PATH="/opt/java/bin:/usr/share/dotnet:${PATH}"
RUN mkdir -p data && python -m runner.build --force \
    && python -c "from runner import genrun, programs; [genrun.build(m) for m in programs.BATCH if m != 'CBACT04C']"
COPY --from=langs /w/build/lang ./build/lang
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
