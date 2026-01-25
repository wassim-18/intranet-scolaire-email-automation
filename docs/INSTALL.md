# Installation — Intranet scolaire (Debian)

## Prérequis
- Debian 12
- Python 3.11+ (ou version Debian)
- Nginx
- Gunicorn
- Postfix
- (option) Certbot

## Installation (base)
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3-venv python3-pip nginx postfix -y

