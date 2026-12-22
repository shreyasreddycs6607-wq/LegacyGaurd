FROM node:22-slim AS web
WORKDIR /w/web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
COPY samples/ /w/samples/
ENV VITE_API_BASE=""
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends gnucobol3 gcc libc6-dev && rm -rf /var/lib/apt/lists/* \
    && cobc --version | head -n 1 | grep -F "3.1.2"
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=web /w/web/dist ./web/dist
RUN mkdir -p data && python -m runner.build --force \
    && python -c "from runner import genrun, programs; [genrun.build(m) for m in programs.BATCH if m != 'CBACT04C']"
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
