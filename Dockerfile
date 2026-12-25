FROM python:3.12-slim

# LibreOffice converts DOCX and PPTX to PDF. Carlito and Caladea match the widths of
# Calibri and Cambria, so Word documents keep their layout.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libreoffice-writer-nogui libreoffice-impress-nogui \
        fonts-liberation fonts-dejavu-core fonts-crosextra-carlito fonts-crosextra-caladea \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/models \
    HF_HUB_DISABLE_TELEMETRY=1 \
    GRADIO_ANALYTICS_ENABLED=False

WORKDIR /app
COPY requirements.txt .
# The CPU build of torch satisfies the plain version in requirements.txt.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        "$(grep '^torch==' requirements.txt)" \
    && pip install --no-cache-dir -r requirements.txt

# Without this, Transformers downloads a second 1.2 GB copy of the summarizer from
# an unpinned revision, because the pinned one has no safetensors file.
ENV DISABLE_SAFETENSORS_CONVERSION=1

# Run as an ordinary user. /models must belong to it before the volume is mounted.
RUN useradd --create-home --uid 1000 documind \
    && mkdir -p /models \
    && chown documind:documind /models
# pip is not needed at run time, and the base image ships one with known issues.
RUN pip uninstall --yes --root-user-action=ignore pip
COPY . .
USER documind

EXPOSE 7860
CMD ["python", "app.py"]
