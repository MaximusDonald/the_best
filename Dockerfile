FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /projet
COPY application/requirements.txt application/requirements.txt
RUN pip install --no-cache-dir -r application/requirements.txt
COPY notebooks notebooks
COPY application application
ENV STOCKAGE=/stockage KAGGLEHUB_CACHE=/stockage/kaggle
VOLUME /stockage
EXPOSE 8000
CMD ["uvicorn", "application.serveur.main:app", "--host", "0.0.0.0", "--port", "8000"]
