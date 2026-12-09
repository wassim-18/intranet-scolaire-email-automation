# Intranet scolaire | Préparer un courriel de classe

![Application locale Elbaraa : aperçu d’un courriel individuel en mode simulation](./elbaraa-capture.png)

*Capture de l’application Python, avec un destinataire fictif et sans envoi de courriel.*


**[⬇ Télécharger Elbaraa pour Windows](https://github.com/wassim-18/intranet-scolaire-email-automation/raw/refs/heads/main/Elbaraa-Intranet-Windows.zip)** · [Guide de démarrage](./COMMENCER-ICI.txt)

La version locale Elbaraa est autonome : annuaire des enseignantes et des élèves, import CSV, aperçu et messagerie individuelle. Après extraction, ouvre le guide, puis lance `Lancer-Elbaraa.bat` avec Python 3.11 ou plus récent. Commence en mode simulation. L’envoi réel demande une configuration SMTP personnelle. L’archive ne contient que des données fictives.


**[▶ Essayer la démo interactive : écrire à un parent](https://wassim-18.github.io/Portfolio/demo-message-parent.html)**

Démo autonome : choisis un parent fictif, rédige un message et vérifie l’aperçu. Aucun courriel n’est envoyé.


**Prototype Flask pour faciliter la communication avec les parents.** Le scénario : sélectionner une classe, personnaliser un modèle de message, vérifier l’aperçu, puis transmettre les courriels via un relais SMTP. L’aperçu permet de relire le texte avant un envoi groupé.

```mermaid
flowchart LR
  A["Sélectionner une classe"] --> B["Rédiger le message"]
  B --> C["Relire l’aperçu"]
  C --> D["Confirmer l’envoi"]
  D --> E["Relais SMTP"]
```

*Schéma du parcours visé, et non d’un déploiement vérifié.*

## Ce que contient le dépôt

| Élément | État du code publié |
| --- | --- |
| Application Flask | Point d’entrée et fabrique d’application présents; le module d’administration importé n’est pas publié. |
| Connexion | Route de démonstration avec identifiants codés en dur; à remplacer avant toute exposition. |
| Courriels | Fonction SMTP dans le dépôt, sans preuve d’intégration au parcours complet ni d’envoi réel. |
| Modèles, aperçu et classes | Parcours visé; les gabarits, le schéma SQLite et les données de démonstration ne sont pas fournis. |
| Hébergement Linux | Nginx, Gunicorn et Postfix décrivent l’architecture cible; pas un service en ligne. |

## Reprendre le prototype

1. Compléter et tester la fabrique Flask : récupérer le module d’administration et les modèles HTML manquants.
2. Créer un jeu de données **entièrement fictif** et une boîte de test qui intercepte les messages. Commencer par vérifier l’aperçu, notamment les variables manquantes et le nombre de destinataires.
3. Remplacer la connexion de démonstration, stocker les secrets dans l’environnement et vérifier que l’envoi ne peut partir qu’après confirmation. Prévoir une journalisation sans contenu de message ni adresse de destinataire.
4. Une fois le parcours local validé, consulter l’architecture cible pour préparer un déploiement. **La version publiée ne démarre pas en l’état** : les instructions historiques ne remplacent pas les composants manquants.

[Point d’entrée Python](run.py) · [Fabrique Flask](src/app.py) · [Fonction SMTP](src/routes/src/mail.py) · [Architecture cible](docs/ARCHITECTURE.md)

**Wassim Ben Younes** · [Portfolio](https://wassim-18.github.io/Portfolio/)
