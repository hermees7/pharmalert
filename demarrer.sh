#!/bin/sh
# Lance PharmAlerte sur votre ordinateur (Mac ou Linux), avec Docker Desktop.
# Usage : ./demarrer.sh        Arrêt : docker compose down
set -e
cd "$(dirname "$0")"

if ! docker info >/dev/null 2>&1; then
  echo "Docker n'est pas démarré. Ouvrez Docker Desktop, attendez qu'il soit prêt, puis relancez ./demarrer.sh"
  exit 1
fi

if [ ! -f .env ]; then
  echo "Création du fichier de configuration .env avec des clés secrètes neuves..."
  SECRET=$(openssl rand -hex 32)
  KEY=$(openssl rand -base64 32 | tr '+/' '-_')
  sed -e "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET|" -e "s|^CREDENTIALS_ENCRYPTION_KEY=.*|CREDENTIALS_ENCRYPTION_KEY=$KEY|" .env.example > .env
fi

echo "Construction et démarrage (la première fois : 3 à 10 minutes)..."
docker compose up --build -d

echo "Attente du démarrage de l'API..."
i=0
until curl -fs http://localhost:8000/api/health >/dev/null 2>&1; do
  i=$((i+1)); [ $i -gt 60 ] && { echo "L'API ne répond pas. Voir : docker compose logs api"; exit 1; }
  sleep 2
done

if [ ! -f .bdpm-importee ]; then
  echo "Import de la Base de données publique des médicaments (1 à 2 minutes)..."
  docker compose run --rm api python -m app.services.bdpm && touch .bdpm-importee
fi

echo ""
echo "PharmAlerte est prêt :"
echo "  Application         : http://localhost:3000"
echo "  Emails d'alerte reçus : http://localhost:8025"
echo "Pour arrêter : docker compose down"
open http://localhost:3000 2>/dev/null || true
