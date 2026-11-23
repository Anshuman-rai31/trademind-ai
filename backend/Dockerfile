FROM python:3.12-slim

WORKDIR /app

# Copy metadata + source (README.md is required by pyproject.toml's readme field)
COPY pyproject.toml README.md ./
COPY trademind/ trademind/

# Install dependencies (skip dev tools to keep image small)
RUN pip install --no-cache-dir .

EXPOSE 8000

CMD ["uvicorn", "trademind.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
