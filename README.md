# Surveillance des créneaux "Massages du CE" (SuperSaaS)

Ce petit projet vérifie toutes les 10 minutes (entre 6h et 22h, heure de
Paris) la page :
https://www.supersaas.fr/schedule/SCHEDULE_ID_REDACTED/SCHEDULE_NAME_REDACTED?view=free

- Si la page contient "Aucun créneau disponible trouvé" → rien ne se passe.
- Sinon (un créneau est disponible) → un e-mail est envoyé à
  **EMAIL_REDACTED**.

Le tout tourne gratuitement dans le cloud via **GitHub Actions**, pas besoin
de laisser un PC allumé.

## 1. Créer le dépôt GitHub

1. Va sur https://github.com/new
2. Crée un dépôt (nom libre, ex. `massage-monitor`), **Privé** de préférence.
	Remplis le formulaire :
	◦ Owner : ton compte GitHub personnel
	◦ Repository name : massage-monitor (ou le nom que tu veux)
	◦ Visibility : coche Private
	◦ Laisse "Add a README" décoché (on a déjà nos fichiers)
	◦ Ne choisis pas de .gitignore ni de licence
	3. Clique sur Create repository.
	4. GitHub affiche une page avec une URL du type :  https://github.com/NadTHV/massage-CSE-monitor.git
	 — garde cette URL, on en aura besoin à l'étape suivante (push du code). 

3. Place tous les fichiers de ce dossier (`monitor.py`, `requirements.txt`,
   `state.json`, `.github/workflows/monitor.yml`) dans ce dépôt, puis commit
   + push. Par exemple depuis ce dossier :

   ```powershell
   cd "C:\Users\ndnthv\files\massage-monitor"
   git init
   git add .
   git commit -m "Surveillance creneaux massages CE"
   git branch -M main
   git remote add origin https://github.com/NadTHV/massage-CSE-monitor.git
   git push -u origin main
   ```

## 2. Créer un mot de passe d'application Gmail

Il faut un compte Gmail capable d'envoyer l'alerte par SMTP :

1. Active la validation en 2 étapes sur ce compte Google (si pas déjà fait) :
   https://myaccount.google.com/security
2. Va sur https://myaccount.google.com/apppasswords
3. Crée un mot de passe d'application (nom libre, ex. "massage-monitor").
   Google te donne un mot de passe de 16 caractères : **garde-le**, c'est
   celui à utiliser (pas ton mot de passe Gmail normal).

Tu peux utiliser ton propre Gmail (EMAIL_REDACTED si c'est un Gmail) ou
un autre compte Gmail dédié à l'envoi.



## 3. Ajouter les secrets dans le dépôt GitHub

Dans le dépôt GitHub → **Settings → Secrets and variables → Actions → New
repository secret**, ajoute :

| Nom                   | Valeur                                              |
|------------------------|------------------------------------------------------|
| `SUPERSAAS_EMAIL`      | ton adresse e-mail de connexion à SuperSaaS           |
| `SUPERSAAS_PASSWORD`   | ton mot de passe SuperSaaS                            |
| `GMAIL_USER`           | l'adresse Gmail qui enverra les alertes               |
| `GMAIL_APP_PASSWORD`   | le mot de passe d'application généré à l'étape 2      |
| `NTFY_TOPIC` (optionnel) | le nom de sujet ntfy.sh choisi dans l'appli (ex. `mon-topic-prive-xxxxx`), pour recevoir en plus une notification push instantanée sur le téléphone |

(L'adresse destinataire `EMAIL_REDACTED` est déjà dans le workflow, pas
besoin de secret pour ça.)



## 4. Activer et tester

1. Onglet **Actions** du dépôt → autorise les workflows s'il te le demande.
2. Clique sur le workflow "Surveillance creneaux massages CE" → **Run
   workflow** pour le lancer manuellement une première fois et vérifier que
   tout fonctionne (regarde les logs).
3. Ensuite il tournera automatiquement toutes les 10 minutes, toute la
   journée ; le script lui-même ignore les exécutions en dehors de la plage
   6h-22h (heure de Paris), donc aucun mail ne sera envoyé la nuit.

## Comportement des alertes

- Un seul e-mail est envoyé au moment où des créneaux deviennent
  disponibles (passage de "aucun" à "disponible").
- Si les créneaux restent disponibles, un rappel est renvoyé toutes les
  2h (réglable via la variable `RESEND_MINUTES` dans le workflow) au cas où
  le premier mail serait passé inaperçu.
- Si la connexion à SuperSaaS échoue (mot de passe changé, compte
  bloqué...), un e-mail d'avertissement est envoyé pour te prévenir que la
  surveillance ne fonctionne plus.

## Remarques

- Le fichier `state.json` est mis à jour automatiquement par le workflow
  (commit automatique) pour se souvenir du dernier état connu entre deux
  exécutions.
- GitHub peut retarder légèrement l'exécution des cron jobs en période de
  forte charge (quelques minutes de décalage possible), c'est normal et
  sans conséquence ici.
