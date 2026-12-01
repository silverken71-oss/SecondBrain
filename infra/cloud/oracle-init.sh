#!/bin/bash
# ============================================================================
# SecondBrain - script d'initialisation Oracle Cloud (cloud-init, lancé en root au 1er démarrage)
# ----------------------------------------------------------------------------
# SEULE LIGNE A MODIFIER : remplacez COLLEZ_ICI_VOTRE_CLE_TAILSCALE par votre clé
# (qui commence par tskey-auth-...), en gardant les apostrophes.
TS_AUTHKEY='COLLEZ_ICI_VOTRE_CLE_TAILSCALE'
# ============================================================================
umask 077
exec >>/var/log/secondbrain-init.log 2>&1
set -eu
export DEBIAN_FRONTEND=noninteractive
echo "== $(date -Is) début de l'installation SecondBrain"
mkdir -p /var/lib/secondbrain
echo installing >/var/lib/secondbrain/state
apt-get update -y
apt-get install -y git
for _ in 1 2 3 4 5; do
  if [ -d /opt/secondbrain/.git ]; then git -C /opt/secondbrain pull --ff-only && break
  else git clone --depth 1 --branch claude/secondbrain-mvp https://github.com/silverken71-oss/SecondBrain /opt/secondbrain && break
  fi
  sleep 20
done
export TS_AUTHKEY
bash /opt/secondbrain/infra/cloud/scripts/00-bootstrap.sh
echo "== $(date -Is) fin"
