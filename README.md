> ## ⚠️ Projet personnel, pas d'intérêt pour vous ⚠️
>
> Je passe mon projet en public, juste pour les Actions gratuites, car il n'a aucun intérêt pour le public car trop personnel.
>
> ## ⚠️ Personal project, no interest to you ⚠️
>
> I'm making my project public just to get the free Actions minutes, since it has no interest to the public — it's way too personal.

# Surveillance des créneaux "Massages du CE" (SuperSaaS)

Ce petit projet vérifie régulièrement (voir fréquence et horaires actuels
configurés sur cron-job.org et dans `monitor.py`) une page de planning
SuperSaaS (identifiant du planning configuré via les secrets
`SUPERSAAS_SCHEDULE_ID` / `SUPERSAAS_SCHEDULE_NAME`, voir section 3) :

- Si la page contient "Aucun créneau disponible trouvé" → rien ne se passe.
- Sinon (un créneau est disponible) → un e-mail est envoyé à l'adresse
  configurée dans le secret `ALERT_TO` (voir section 3).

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

Tu peux utiliser ton propre Gmail (ce sera la valeur du secret `GMAIL_USER`,
voir section 3) ou un autre compte Gmail dédié à l'envoi.



## 3. Ajouter les secrets dans le dépôt GitHub

Dans le dépôt GitHub → **Settings → Secrets and variables → Actions → New
repository secret**, ajoute :

| Nom                   | Valeur                                              |
|------------------------|------------------------------------------------------|
| `SUPERSAAS_EMAIL`      | ton adresse e-mail de connexion à SuperSaaS           |
| `SUPERSAAS_PASSWORD`   | ton mot de passe SuperSaaS                            |
| `SUPERSAAS_SCHEDULE_ID`   | l'identifiant du planning, tel qu'il apparaît dans l'URL de ta page (`supersaas.fr/schedule/<ID>/<NOM>`) |
| `SUPERSAAS_SCHEDULE_NAME` | le nom du planning, tel qu'il apparaît dans l'URL de ta page (partie `<NOM>`) |
| `GMAIL_USER`           | l'adresse Gmail qui enverra les alertes               |
| `GMAIL_APP_PASSWORD`   | le mot de passe d'application généré à l'étape 2      |
| `ALERT_TO`             | l'adresse e-mail destinataire des alertes             |
| `NTFY_TOPIC` (optionnel) | le nom de sujet ntfy.sh choisi dans l'appli (ex. `mon-topic-prive-xxxxx`), pour recevoir en plus une notification push instantanée sur le téléphone |

(L'adresse destinataire, l'identifiant et le nom du planning ne sont plus
écrits en clair dans le code ou le workflow ; ils sont entièrement définis
par les secrets `ALERT_TO`, `SUPERSAAS_SCHEDULE_ID` et
`SUPERSAAS_SCHEDULE_NAME` ci-dessus.)



## 4. Activer et tester

1. Onglet **Actions** du dépôt → autorise les workflows s'il te le demande.
2. Clique sur le workflow "Surveillance creneaux massages CE" → **Run
   workflow** pour le lancer manuellement une première fois et vérifier que
   tout fonctionne (regarde les logs).
3. ⚠️ GitHub n'honore pas de manière fiable les crons internes très fréquents
   (type toutes les 10 min) : en pratique il peut ne déclencher le workflow
   que 3 à 4 fois par jour. Pour un vrai rythme de 10 minutes, il faut
   ajouter un déclencheur externe (voir section 5 ci-dessous). Le cron
   interne du workflow ne sert alors que de filet de sécurité (1 fois/heure).

## 5. Déclencheur externe fiable (cron-job.org)

Pour que le workflow se lance vraiment toutes les 10 minutes, un service
externe gratuit appelle l'API GitHub à intervalle régulier.

### a. Créer un jeton d'accès GitHub (PAT)

1. Va sur https://github.com/settings/personal-access-tokens/new
2. **Resource owner** : ton compte (ex. NadTHV)
3. **Repository access** : *Only select repositories* → choisis
   `massage-CSE-monitor`
4. **Permissions** → **Repository permissions** → **Actions** : *Read and
   write*
5. Choisis une expiration (ex. 1 an), puis **Generate token**.
6. Copie le jeton affiché (il ne sera plus jamais réaffiché) et garde-le de
   côté, il sert uniquement à l'étape suivante.

### b. Configurer cron-job.org

1. Crée un compte gratuit sur https://cron-job.org
2. Dans ton profil (icône en haut à droite) → **Settings**, règle le
   **Timezone** sur `Europe/Paris`.
3. **Create cronjob** :
   - **Title** : `Surveillance massages CE`
   - **URL** :
     `https://api.github.com/repos/NadTHV/massage-CSE-monitor/actions/workflows/monitor.yml/dispatches`
   - **Execution schedule** → onglet **Custom** → coche les heures 6 à 21 et
     "every 10 minutes" (ou utilise l'expression cron avancée
     `*/10 6-21 * * *`)
   - Onglet **Advanced** :
     - **Request method** : `POST`
     - **Headers** : ajoute
       - `Authorization: Bearer <colle ton jeton GitHub ici>`
       - `Accept: application/vnd.github+json`
     - **Body** (raw) : `{"ref":"main"}`
4. Enregistre. cron-job.org appellera désormais GitHub toutes les 10 min
   entre 6h et 22h (heure de Paris) pour déclencher le workflow.

## Comportement des alertes

- Un seul e-mail est envoyé au moment où des créneaux deviennent
  disponibles (passage de "aucun" à "disponible").
- Si les créneaux restent disponibles, un rappel est renvoyé toutes les
  2h (réglable via la variable `RESEND_MINUTES` dans le workflow) au cas où
  le premier mail serait passé inaperçu.
- Si la connexion à SuperSaaS échoue (mot de passe changé, compte
  bloqué...), un e-mail d'avertissement est envoyé pour te prévenir que la
  surveillance ne fonctionne plus.

## Modifier les horaires et la fréquence de surveillance

- **Horaires de surveillance (actuellement 8h-22h)** : modifie les
  constantes `START_HOUR` et `END_HOUR` en haut du fichier `monitor.py`.
  C'est le garde-fou qui empêche le script d'envoyer une alerte en dehors de
  cette plage, même s'il est déclenché.
- **Fréquence de vérification (actuellement toutes les 10 min)** : elle est
  pilotée par le service externe **cron-job.org** (pas par un fichier du
  dépôt). Va sur https://cron-job.org, ouvre la tâche "Surveillance massages
  CE" et modifie son **Execution schedule**.

⚠️ Si tu changes les horaires dans `monitor.py`, pense à aligner les heures
cochées dans cron-job.org, sinon celui-ci déclenchera des exécutions
inutiles en dehors de la plage surveillée.

## Remarques

- Le fichier `state.json` est mis à jour automatiquement par le workflow
  (commit automatique) pour se souvenir du dernier état connu entre deux
  exécutions.
- GitHub peut retarder légèrement l'exécution des cron jobs en période de
  forte charge (quelques minutes de décalage possible), c'est normal et
  sans conséquence ici.

## Consommation de minutes GitHub Actions

Un compte GitHub gratuit dispose de 2000 minutes/mois d'Actions, **partagées
entre tous tes dépôts privés**. Si tu dépasses ce quota sans carte bancaire
enregistrée (ou sans limite de dépenses autorisée), GitHub bloque les
exécutions avec une erreur du type *"recent account payments have failed or
your spending limit needs to be increased"*.

Pour limiter la consommation, le workflow utilise l'image Docker officielle
`mcr.microsoft.com/playwright/python` qui contient déjà Chromium et ses
dépendances système préinstallés : chaque run n'a donc plus besoin de les
re-télécharger/installer, ce qui réduit fortement sa durée.

Si le quota est malgré tout dépassé (plusieurs projets, fréquence élevée…),
les solutions restantes sont : réduire la fréquence des vérifications
(cron-job.org), rendre le dépôt public (minutes Actions illimitées et
gratuites), ou ajouter une carte bancaire/un budget de dépenses sur
https://github.com/settings/billing.
