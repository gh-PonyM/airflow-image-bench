FROM apache/airflow:2.10.5-python3.12
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
RUN rm /home/airflow/.local/bin/uv
USER root
RUN mkdir /app && chown -R airflow:root /app
