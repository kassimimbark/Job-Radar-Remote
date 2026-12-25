# Job Radar Remote

Radar statique d'offres d'emploi en télétravail, déployé sur **GitHub Pages** et alimenté automatiquement toutes les 4 heures par **GitHub Actions** sans base de données externe.

## Domaines surveillés

1. **Instructional Design & E-learning** (Storyline, SCORM, xAPI, LMS, ingénierie pédagogique…)
2. **Vacations & formation IA** (enseignants vacataires, Python, AI Trainer, remote international, établissements marocains…)
3. **Emploi public — Maroc** (fonction publique, concours, ministères, OFPPT…)
4. **IA & Data / EdTech** (LLM, Machine Learning, Data Engineering, Learning Analytics, EdTech…)
5. **Développement Python / Web** (Python, Django, FastAPI, TypeScript, React, Full Stack…)

Les mots-clés de ces catégories sont alignés sur le guide fourni pour le télétravail international et les vacations au Maroc. Les variantes françaises/anglais, les intitulés de poste, les modalités remote et les établissements sont ajoutés dans `scripts/fetch_jobs.py`.

## Architecture

```text
.
├── index.html                        # Interface statique (HTML5)
├── style.css                         # Feuille de style responsive
├── app.js                            # Logique client (aucun appel CORS externe)
├── scripts/
│   └── fetch_jobs.py                 # Collecteur RSS/API (Python 3 stdlib uniquement)
├── data/
│   ├── latest.json                   # Vue globale récente (300 offres max) + dates + updated_at
│   └── archive/
│       └── YYYY-MM-DD.json           # Archives figées par jour (30 jours max)
└── .github/
    └── workflows/
        └── update_jobs.yml           # Cron toutes les 4h + workflow_dispatch
```

## Fonctionnement

- **Collecte & déduplication** : `scripts/fetch_jobs.py` interroge des flux RSS et API publiques (Remotive, Jobicy, Arbeitnow, RemoteOK, We Work Remotely), filtre par mots-clés, calcule une empreinte `SHA-256(titre|lien)` et n'écrit dans `data/` que si de nouvelles offres (ou une purge > 30 jours) ont lieu.
- **Historique borné** : `data/latest.json` conserve au plus 300 offres récentes et `data/archive/` conserve au plus 30 jours d'historique.
- **Automatisation** : `.github/workflows/update_jobs.yml` s'exécute selon `cron: '0 */4 * * *'` (et manuellement via `workflow_dispatch`) et ne crée un commit que si `data/` a changé.

## Déploiement sur GitHub Pages

1. Créer un dépôt **public** sur GitHub et pousser la branche `main`.
2. Aller dans **Settings → Pages → Build and deployment** :
   - Source : **Deploy from a branch**
   - Branch : `main` / `/ (root)`
3. Dans **Settings → Actions → General → Workflow permissions**, vérifier que **Read and write permissions** est activé pour permettre le commit automatique de `data/`.
