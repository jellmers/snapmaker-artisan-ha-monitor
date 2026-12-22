FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt requirements-app.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-app.txt
COPY monitor/ /app/monitor/
COPY dashboard.yaml bootstrap.py dashboard_install.py /app/
CMD ["python", "-u", "/app/bootstrap.py"]
