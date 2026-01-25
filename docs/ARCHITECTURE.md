# Architecture — Intranet scolaire

## Vue d’ensemble
Utilisateur (navigateur) → Nginx (reverse proxy) → Gunicorn → Flask → SQLite  
Flask → Postfix (SMTP) → Internet/Serveur mail

## Flux “envoi email”
1. L’enseignant sélectionne un groupe/classe
2. L’application construit un message depuis un template
3. Récupération des emails depuis la DB
4. Envoi via SMTP (Postfix)
5. Log de chaque envoi (succès/échec)

## Composants
- Nginx : TLS, reverse proxy, headers de sécurité
- Gunicorn : service applicatif
- Flask : routes, templates, logique métier
- SQLite : données (élèves/parents/messages)
- Postfix : relay SMTP (local ou vers un relais)

