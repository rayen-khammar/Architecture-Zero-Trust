#!/usr/bin/env bash
# N5 – PC employé 2 vers PC employé 1 (même segment).
# Lancer depuis : PC employé 2
# Attendu A et B : possible (limite connue : hors pare-feu).
source "$(dirname "$0")/../config.sh"
ping -c 3 -W 2 "$PC1"
