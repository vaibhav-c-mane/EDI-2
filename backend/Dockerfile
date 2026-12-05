# Backend image. Build from the REPOSITORY ROOT so the dataset and research results are included:
#   docker build -f backend/Dockerfile -t healthcare-backend .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# libgomp is needed by LightGBM
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend backend
COPY data/hospital_daily_operations_synthetic.csv data/hospital_daily_operations_synthetic.csv
COPY data/real_italy_regional_hospital_daily.csv data/real_italy_regional_hospital_daily.csv
COPY research/results/*.json research/results/

WORKDIR /srv/backend
EXPOSE 8000
# Render/most hosts pass the port in $PORT
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
