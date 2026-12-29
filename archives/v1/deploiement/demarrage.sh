#!/usr/bin/env bash
# Execute par la machine a chaque demarrage : installe Docker, recupere le code, lance l'application.
set -euo pipefail
DEPOT=https://github.com/MaximusDonald/the_best.git
if ! command -v docker >/dev/null || ! command -v git >/dev/null; then
  apt-get update && apt-get install -y docker.io git
fi
if [[ ! -f /memoire_tampon ]]; then            # marge de securite pour les pics de memoire
  fallocate -l 4G /memoire_tampon && chmod 600 /memoire_tampon && mkswap /memoire_tampon
fi
swapon /memoire_tampon 2>/dev/null || true
mkdir -p /opt/stockage
if [[ -d /opt/projet/.git ]]; then
  git -C /opt/projet fetch -q --depth 1 origin main && git -C /opt/projet reset -q --hard origin/main
else
  git clone -q --depth 1 "$DEPOT" /opt/projet
fi
IMAGE=merite:$(git -C /opt/projet rev-parse --short HEAD)
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker build -t "$IMAGE" /opt/projet
if [[ "$(docker inspect -f '{{.Config.Image}} {{.State.Running}}' merite 2>/dev/null)" != "$IMAGE true" ]]; then
  docker rm -f merite 2>/dev/null || true
  docker run -d --name merite --restart unless-stopped -p 80:8000 -v /opt/stockage:/stockage "$IMAGE"
fi
docker image prune -af >/dev/null
echo "Application prete : $IMAGE"
