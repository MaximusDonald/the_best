#!/usr/bin/env bash
# Deploie l'application sur une machine Compute Engine. A lancer depuis Cloud Shell :
#   bash deploiement/gcp.sh creer
set -euo pipefail
NOM=${NOM:-merite-ou-vote}
ZONE=${ZONE:-us-central1-a}
REGION=${ZONE%-*}
GRANDE=${GRANDE:-e2-highmem-2}      # 16 Go : pour le calcul
PETITE=${PETITE:-e2-small}          # 2 Go : suffit pour afficher les resultats
ICI=$(cd "$(dirname "$0")" && pwd)

PROJET=$(gcloud config get-value project 2>/dev/null || true)
if [[ -z "$PROJET" || "$PROJET" == "(unset)" ]]; then
  echo "Choisis d'abord ton projet : gcloud config set project ID_DU_PROJET"; exit 1
fi
adresse() { gcloud compute addresses describe "$NOM" --region "$REGION" --format='value(address)'; }
sur_la_machine() { gcloud compute ssh "$NOM" --zone "$ZONE" --command "$1"; }
taille() {
  gcloud compute instances stop "$NOM" --zone "$ZONE"
  gcloud compute instances set-machine-type "$NOM" --zone "$ZONE" --machine-type "$1"
  gcloud compute instances start "$NOM" --zone "$ZONE"
  echo "Machine $1. L'application revient dans une ou deux minutes : http://$(adresse)"
}

case "${1:-aide}" in
  creer)
    gcloud services enable compute.googleapis.com
    gcloud compute addresses describe "$NOM" --region "$REGION" >/dev/null 2>&1 ||
      gcloud compute addresses create "$NOM" --region "$REGION"
    gcloud compute firewall-rules describe "$NOM-web" >/dev/null 2>&1 ||
      gcloud compute firewall-rules create "$NOM-web" --allow tcp:80 --target-tags "$NOM"
    gcloud compute instances describe "$NOM" --zone "$ZONE" >/dev/null 2>&1 ||
      gcloud compute instances create "$NOM" --zone "$ZONE" --machine-type "$GRANDE" \
        --image-family debian-12 --image-project debian-cloud --boot-disk-size 30GB --boot-disk-type pd-balanced \
        --address "$(adresse)" --tags "$NOM" --no-service-account --no-scopes \
        --metadata-from-file "startup-script=$ICI/demarrage.sh"
    echo "Machine creee. L'installation prend quelques minutes, puis ouvre : http://$(adresse)" ;;
  etat)     echo "http://$(adresse)"; curl -s --max-time 10 "http://$(adresse)/api/tache" || echo "Pas encore prete." ; echo ;;
  journal)  sur_la_machine "sudo journalctl -u google-startup-scripts -n 25 --no-pager; sudo docker logs --tail 30 merite; sudo tail -n 25 /opt/stockage/travail/*/journal.txt" ;;
  maj)      sur_la_machine "sudo google_metadata_script_runner startup" ;;
  recalculer) sur_la_machine "sudo rm -rf /opt/stockage/saisons /opt/stockage/travail && sudo docker restart merite" ;;
  reduire)  taille "$PETITE" ;;
  agrandir) taille "$GRANDE" ;;
  supprimer)
    gcloud compute instances delete "$NOM" --zone "$ZONE"        # demande confirmation ; efface aussi le disque
    gcloud compute addresses delete "$NOM" --region "$REGION" --quiet
    gcloud compute firewall-rules delete "$NOM-web" --quiet ;;
  *) echo "Usage : bash deploiement/gcp.sh creer | etat | journal | maj | recalculer | reduire | agrandir | supprimer" ;;
esac
