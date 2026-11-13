FROM python:3.12-slim
WORKDIR /srv/backend
COPY . .
RUN pip install --no-cache-dir -e ".[dev]"
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--log-config", "log_config.json"]
