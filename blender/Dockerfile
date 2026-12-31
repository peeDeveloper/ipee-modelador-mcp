FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libx11-6 libxrender1 libxfixes3 libxi6 libxkbcommon0 libsm6 libgl1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir bpy==5.3.1
COPY *.py /app/
CMD ["python", "/app/servico.py"]
