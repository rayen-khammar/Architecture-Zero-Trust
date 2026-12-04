#!/usr/bin/env bash
# N2 – Le site interroge la base de données (MySQL 3306).
# Lancer depuis : Serveur web (10.0.10.10)
# Attendu A : autorisé.  Attendu B : autorisé (une machine, un port).
source "$(dirname "$0")/../config.sh"
teste_port "$DB" 3306
