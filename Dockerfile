FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY noutmetr noutmetr
COPY data data
ENV PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
CMD ["python", "-m", "uvicorn", "noutmetr.web.app:app", "--host", "0.0.0.0", "--port", "8000"]
