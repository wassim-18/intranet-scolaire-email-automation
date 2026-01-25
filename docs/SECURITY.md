# Sécurité — bonnes pratiques

## Secrets
- Ne jamais committer : mots de passe SMTP, clés API, tokens
- Utiliser un fichier `.env` non versionné
- Fournir `.env.example` uniquement

## Durcissement (recommandations)
- TLS (Let’s Encrypt) sur Nginx
- Headers de sécurité (HSTS, X-Frame-Options, etc.)
- Comptes Linux dédiés (service non-root)
- Journaux centralisés (journalctl, /var/log/nginx/)
- Limiter l’accès admin (IP allowlist si possible)

## Email
- Éviter d’être un “open relay”
- Vérifier SPF/DKIM/DMARC si domaine réel

