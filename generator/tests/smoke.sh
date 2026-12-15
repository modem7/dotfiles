#!/bin/sh
# Runs inside a fresh debian/ubuntu container: generate the minimal preset and start zsh.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq zsh git python3 wget ca-certificates >/dev/null
useradd -m tester
su - tester -c 'PYTHONDONTWRITEBYTECODE=1 python3 /src/generator/zshgen.py --preset minimal --yes && zsh -ic exit'
