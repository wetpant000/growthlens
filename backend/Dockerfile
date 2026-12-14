# Full GrowthLens backend (with FinBERT) for any Docker host with about 1 GB of free RAM. Serves on port 7860.
FROM python:3.11-slim

# LightGBM needs the OpenMP runtime
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

# Run as a normal user (uid 1000) that owns every folder the app writes to
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH HF_HOME=/home/user/.cache/huggingface PYTHONUNBUFFERED=1
RUN mkdir -p /home/user/app
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user . .
# Download FinBERT during the build so the first start doesn't wait for it
RUN python -c "from transformers import pipeline; pipeline('text-classification', model='ProsusAI/finbert')"

EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
