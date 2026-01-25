# 🏫 Intranet scolaire — Envoi d’emails automatisés (Flask)

## 🎯 Objectif
Développer un intranet pour faciliter la communication école-parents : gestion de messages,
personnalisation à partir d’une base de données, et envoi d’emails automatisés via un serveur SMTP.

## 🧱 Fonctionnalités
- Interface web (enseignants / administration)
- Messages personnalisés (modèle + variables)
- Base de données (SQLite au départ, extensible)
- Envoi d’emails via Postfix (SMTP)
- Déploiement Linux : Nginx + Gunicorn

## 🏗️ Architecture
- **Frontend** : pages HTML (Flask templates)
- **Backend** : Flask (Python)
- **DB** : SQLite (puis migration possible)
- **Reverse proxy** : Nginx
- **App server** : Gunicorn
- **SMTP** : Postfix

👉 Détails : `docs/ARCHITECTURE.md`

## ⚙️ Déploiement (résumé)
1. Installer dépendances Python
2. Configurer `.env`
3. Lancer Gunicorn (systemd)
4. Configurer Nginx
5. Tester envoi email (Postfix)

👉 Procédure complète : `docs/INSTALL.md`

## 🔐 Sécurité
- Pas de secrets dans le repo
- Exemple `.env` fourni
- Recommandations de durcissement (Nginx/SMTP)

👉 Voir : `docs/SECURITY.md`

## 📸 Preuves
Captures d’écran : `screenshots/`

## 👨‍💻 Auteur
Wassim Ben Younes — AEC Infrastructure informatique & cybersécurité
Portfolio : https://wassim-18.github.io/Portfolio/
