FROM python:3.11-slim
ENV PYTHONPATH=/srv/src PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
COPY src/ /srv/src/
EXPOSE 23011
CMD ["python", "-m", "flowquilt", "--reel", "/data", "serve", "--host", "0.0.0.0"]
