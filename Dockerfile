FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY pyproject.toml README.md /app/
COPY src /app/src
COPY examples /app/examples
COPY docs /app/docs
COPY PROJECT_NOTES.md AGENTS.md /app/

RUN pip install --no-cache-dir -e .

EXPOSE 8000

CMD ["uvicorn", "world_twin.api.main:app", "--host", "0.0.0.0", "--port", "8000"]

