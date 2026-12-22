FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 WEISHI_WORKSPACE_DIST=/srv/web
WORKDIR /srv/weishi/api
COPY api/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY api/ ./
COPY web/ /srv/web/
USER 10001:10001
