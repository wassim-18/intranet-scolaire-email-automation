📄 INSTALL.md — VERSION COMPLÈTE
# 📦 Installation complète — Intranet scolaire (Flask)

Ce guide décrit l’installation complète de l’intranet scolaire
avec Flask, Gunicorn, Nginx et Postfix sur Debian 12.

---

## 1️⃣ Prérequis

### Système
- Debian 12 (serveur)
- Accès sudo / root
- Connexion Internet

### Réseau
Ports ouverts :
- 22 (SSH)
- 80 (HTTP)
- 443 (HTTPS – optionnel)
- 25 (SMTP local)

---

## 2️⃣ Mise à jour du système

`bash
sudo apt update && sudo apt upgrade -y

3️⃣ Installation des paquets nécessaires
sudo apt install -y \
nginx \
postfix \
python3 \
python3-venv \
python3-pip \
git \
ufw

4️⃣ Configuration du pare-feu (UFW)
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
sudo ufw status

5️⃣ Création du dossier du projet
sudo mkdir /opt/intranet
sudo chown $USER:$USER /opt/intranet
cd /opt/intranet

6️⃣ Récupération du projet
Si GitHub
git clone https://github.com/wassim-18/intranet-scolaire-email-automation.git .


OU copier manuellement ton code dans /opt/intranet.

7️⃣ Création de l’environnement Python
python3 -m venv venv
source venv/bin/activate


Installation des dépendances :

pip install flask gunicorn python-dotenv

8️⃣ Configuration des variables d’environnement

Créer le fichier :

nano .env


Contenu :

FLASK_ENV=production
SECRET_KEY=ChangeMe123

DB_PATH=/opt/intranet/app.db

SMTP_HOST=127.0.0.1
SMTP_PORT=25
MAIL_FROM=no-reply@ecole.local


Sécuriser :

chmod 600 .env

9️⃣ Création de la base de données

Dans ton projet Flask (exemple) :

python init_db.py


OU

touch app.db


(selon ton code)

🔟 Test local Flask

Avant déploiement :

export FLASK_APP=app.py
flask run --host=0.0.0.0


Test navigateur :

http://IP_SERVEUR:5000


Si OK → continuer.

1️⃣1️⃣ Configuration de Gunicorn

Créer service :

sudo nano /etc/systemd/system/intranet.service


Contenu :

[Unit]
Description=Intranet scolaire Flask
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/opt/intranet
EnvironmentFile=/opt/intranet/.env
ExecStart=/opt/intranet/venv/bin/gunicorn \
  --workers 3 \
  --bind 127.0.0.1:8000 \
  app:app

Restart=always

[Install]
WantedBy=multi-user.target


Activer :

sudo systemctl daemon-reload
sudo systemctl enable intranet
sudo systemctl start intranet
sudo systemctl status intranet

1️⃣2️⃣ Configuration Nginx

Créer site :

sudo nano /etc/nginx/sites-available/intranet


Contenu :

server {
    listen 80;
    server_name intranet.ecole.local;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}


Activer :

sudo ln -s /etc/nginx/sites-available/intranet /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

1️⃣3️⃣ Configuration Postfix (SMTP)

Pendant installation :
Type → Internet Site

Nom domaine :

ecole.local


Vérifier :

sudo systemctl status postfix


Test email :

echo "Test Intranet" | mail -s "Test" user@localhost

1️⃣4️⃣ Sécurisation SSH
sudo nano /etc/ssh/sshd_config


Modifier :

PermitRootLogin no
PasswordAuthentication yes


Puis :

sudo systemctl restart ssh

1️⃣5️⃣ HTTPS (Optionnel – Let’s Encrypt)
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx

1️⃣6️⃣ Vérification finale
Services
systemctl status intranet
systemctl status nginx
systemctl status postfix

Ports
ss -tulnp

Logs
journalctl -u intranet
tail -f /var/log/nginx/error.log
tail -f /var/log/mail.log

1️⃣7️⃣ Dépannage
Gunicorn ne démarre pas
journalctl -u intranet -xe

Email non envoyé
tail -f /var/log/mail.log

Site inaccessible
sudo nginx -t
sudo systemctl restart nginx

👨‍💻 Auteur

Wassim Ben Younes
AEC — Infrastructure & Cybersécurité
Portfolio : https://wassim-18.github.io/Portfolio/
