# Lifestyle Health Check — Full-Stack ML with CI/CD, Docker and AWS

Binary classifier (`healthy` vs `diseased`) trained on `health_lifestyle_classification.csv`
using the ensemble method from:

> Huang W., Ying T.W., Chin W.L.C. *et al.* "Application of ensemble machine learning algorithms on
> lifestyle factors and wearables for cardiovascular risk prediction." *Scientific Reports* 12, 1033 (2022).

An **Angular** single-page form calls a **PHP** backend API, which forwards the request to a Python
**Flask** service that runs the model. **GitHub Actions** tests each part, **Docker Compose** runs all
three containers with one command, and the same stack is deployed on **AWS EC2**.

## Model

| Item | Choice (following the paper's classification phase) |
|---|---|
| Task | Binary classification, target column `target` (positive class = `diseased`, 29.9 %) |
| Base learners | Gaussian Naive Bayes, Random Forest, linear Support Vector Classifier |
| Ensemble | Majority (hard) vote |
| Class imbalance | SMOTE oversampling, applied to training folds only (`imblearn` pipeline) |
| Validation | Stratified 5-fold cross-validation (80 / 20) |
| Metrics | Sensitivity, specificity, PPV, NPV, F1, AUC (mean, SD, 95 % CI) |
| Feature importance | Absolute linear-SVC coefficients |
| Preprocessing | Median imputation + standard scaling (numbers); `"None"` imputation + one-hot (categories) |
| Inputs | 37 raw features (20 numeric, 17 categorical) |

Not reproduced: the paper's regression phase and decision node (they need a continuous calcium score,
which this dataset does not have) and the Framingham comparison (needs HDL / diabetes columns).

Dropped columns: `survey_code` (ID), `electrolyte_level`, `environmental_risk_score`,
`gene_marker_flag` (constants), `bmi_estimated`, `bmi_scaled`, `bmi_corrected`, `height`, `weight`
(duplicates of `bmi`), `daily_supplement_dosage` (negative dosages).

### Cross-validated results (5-fold)

| Model | Sensitivity | Specificity | F1 | AUC |
|---|---|---|---|---|
| **Ensemble** | 0.169 | 0.832 | 0.216 | **0.500** |
| Naive Bayes | 0.243 | 0.757 | 0.268 | 0.500 |
| Random Forest | 0.000 | 1.000 | 0.000 | 0.500 |
| Linear SVC | 0.495 | 0.508 | 0.374 | 0.501 |

**Important:** AUC ≈ 0.50 means the predictions are no better than chance. Every feature has a
correlation with the target below 0.011 and the disease rate is ~30 % in every category, so this dataset
has no learnable signal. The pipeline is correct; the data cannot support a useful model. Full numbers:
`docs/model_metrics.json`.

## Run it on your computer (Windows)

Needs Python 3.12+, Node.js 22+ (LTS) and Git.

**Easiest:** double-click in this order
1. `setup.bat` — creates `.venv`, installs Python and Angular packages (once)
2. `start_backend.bat` — Flask on http://127.0.0.1:5000 (leave the window open)
3. `start_frontend.bat` — Angular on http://localhost:4200 (leave the window open, opens the browser)

**Manual commands** (PowerShell, from the project folder):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python backend\test_pipeline.py          # direct inference -> PASS: local inference
python -m pytest -q backend\tests        # 7 passed
python backend\app.py                    # Terminal 1: Flask (keep open)

cd frontend; npm ci; npx ng serve --open # Terminal 2: Angular (proxy to Flask is built in)
```

Test the API: `curl.exe --noproxy "*" -X POST http://127.0.0.1:5000/predict -H "Content-Type: application/json" --data-binary "@backend/test_payload.json"`

### Retraining

Put the full CSV at `data/raw/health_lifestyle_classification.csv` (not committed, 53 MB), then:

```powershell
python backend\train_model.py            # ~2 min; writes backend\models\model_bundle.joblib
python backend\make_payload.py           # writes backend\test_payload.json
python backend\export_frontend_schema.py # keeps the Angular form in sync with the model
```

## API

| Route | Method | Purpose |
|---|---|---|
| `/health` | GET | Status, feature count, model version |
| `/schema` | GET | Feature names, ranges and allowed categories |
| `/predict` | POST | JSON with all 37 features → `prediction`, each model's `votes`, `agreement` |

The API rejects missing or extra keys, non-numbers, out-of-range numbers and unknown categories (HTTP 400).

## CI/CD

| Workflow | Runs when | What it checks |
|---|---|---|
| `backend-ci.yml` | `backend/` or `php-api/` changes | PHP lint + PHP unit tests, Python pytest |
| `frontend-ci.yml` | `frontend/` changes | Angular unit tests + production build |
| `integration-e2e.yml` | every push / PR to `main` | builds all 3 containers with Docker Compose and tests frontend -> PHP API -> ML service |
| `cd.yml` | after Integration E2E passes | pushes the 3 Docker images to ghcr.io |
| `pages.yml` | every push to `main` | static Angular demo on GitHub Pages |

Backend and frontend have separate workflows, so a failure is reported independently for each part;
the integration workflow is the combined quality gate.

GitHub Pages hosts only the static Angular page. It shows the notice *"Static GitHub Pages
Demonstration"* and disables the check button, because Pages cannot run a backend.

## Run everything with Docker (one command)

Needs only Docker Desktop.

```powershell
docker compose up --build
```

or double-click `docker_start.bat`. Then open **http://localhost:8080**.

```
browser -> frontend (Angular + nginx, port 8080)
              |  /api/...
              v
           php-api (PHP 8.3 + Apache, port 8000)   <- public backend API
              |  http://ml:5000
              v
           ml (Python Flask: ensemble model + recommendation novelty, internal only)
```

| Container | Folder | Image | Role |
|---|---|---|---|
| `frontend` | `frontend/` | multi-stage: `node:22-alpine` build -> `nginx:alpine` | serves the Angular page, proxies `/api` to PHP |
| `php-api` | `php-api/` | multi-stage: `php:8.3-cli` lint + tests -> `php:8.3-apache` | REST API: routing, CORS, input checks, forwards to the model |
| `ml` | `backend/` | multi-stage `python:3.12-slim` | loads the trained model, returns prediction + recommendations |

PHP API routes (test in a browser or Postman on port 8000):

| Route | Method | Purpose |
|---|---|---|
| `/api/ping` | GET | PHP API is alive |
| `/api/health` | GET | PHP API + ML service status |
| `/api/schema` | GET | model input features |
| `/api/metrics` | GET | cross-validation results (`docs/model_metrics.json`) |
| `/api/predict` | POST | prediction, model votes and recommendations |

Ports can be changed by copying `.env.example` to `.env`. Stop everything with `docker compose down`
(or `docker_stop.bat`).

## Deploy on AWS EC2

1. Launch an **Ubuntu 24.04** EC2 instance (t3.small or larger; t2.micro is too small to build Angular),
   20 GB disk, and download the key pair.
2. Security Group inbound rules: **22** (SSH, My IP only) and **80** (HTTP, Anywhere).
3. Connect with SSH and run:

```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
sudo usermod -aG docker $USER && newgrp docker
git clone https://github.com/kashan-2005/DevOps-Lab.git && cd DevOps-Lab
echo "WEB_PORT=80" > .env
docker compose up -d --build
docker compose ps
```

4. Open `http://<EC2 public IP>/` in a browser. The page calls `/api/...` on the same address, so no
   URL has to be changed.
5. Stop the instance after the demo so it does not cost money.

## Ansible automation (runtime configuration of the containers)

`ansible/inventory.ini` lists the three running containers and `ansible/install_monitoring.yml`
installs monitoring tools (`htop`, `procps`, `curl`) inside each of them and verifies the result.
Ansible reaches the containers with `docker exec` (the `community.docker.docker` connection), so no
SSH server is needed inside them.

Run on the EC2 server (or any machine where the stack is running):

```bash
sudo apt-get install -y ansible
cd ansible
sudo ansible-playbook -i inventory.ini install_monitoring.yml   # 1st run: changed=1 per container
sudo ansible-playbook -i inventory.ini install_monitoring.yml   # 2nd run: changed=0 (idempotent)
```

The second run reports `changed=0` for every container, which proves the playbook is idempotent:
it only installs what is missing and never repeats work.

## Research paper

The manuscript is in `paper/`: `main.tex` and `refs.bib` (IEEE journal format, ready for Overleaf)
and the compiled `main.pdf`. It includes a "Reproducibility and DevOps Pipeline" section that
describes the CI workflows, the containers, the AWS EC2 deployment and the Ansible playbook.

## Project layout

```
backend/   Python ML service: app.py, recommendations.py (novelty), train_model.py,
           models/model_bundle.joblib, tests/, Dockerfile
php-api/   PHP backend API: public/index.php (routes), src/helpers.php, tests/run.php, Dockerfile
frontend/  Angular 22 app (src/app/...), Dockerfile, nginx.conf
data/      sample_inputs.csv (1 row)          docs/   model_metrics.json
ansible/   inventory.ini, install_monitoring.yml, ansible.cfg
paper/     main.tex, refs.bib, main.pdf (research paper)
compose.yaml, .env.example, docker_start.bat, docker_stop.bat
.github/workflows/  backend-ci.yml, frontend-ci.yml, integration-e2e.yml, cd.yml, pages.yml
```

Research and teaching prototype only. Not a medical device and not medical advice.

## Novelty — Explainable improvement recommendations

The base ensemble (Huang et al., 2022) only outputs a label (healthy / diseased)
and the three model votes. This project extends it with an **explainable,
personalised recommendation layer** that turns the prediction into action.

After each prediction, `backend/recommendations.py` inspects only the user's
**modifiable** lifestyle factors (BMI, blood pressure, cholesterol, glucose,
physical activity, daily steps, sleep, screen time, sugar, water, stress,
smoking, alcohol, exercise). Each factor is compared with an evidence-based
healthy target (WHO / ACC-AHA / ADA-style thresholds). For every factor outside
its target it returns a suggestion with:

- the **factor** and your current value,
- the **target** range,
- a **severity** (high / medium / low), and
- a concrete **action** ("what to improve and how").

Suggestions are ranked so the highest-impact, most out-of-range factors appear
first. Non-modifiable factors (age, gender, family history, income …) are never
turned into advice.

The `/predict` API response therefore gains two fields:

```json
{
  "prediction": "diseased",
  "votes": { "...": "..." },
  "recommendation_summary": "7 areas to improve (4 high priority). ...",
  "suggestions": [
    {
      "factor": "bmi", "label": "Body mass index",
      "your_value": "36 kg/m²", "target": "18.5-24.9 kg/m²",
      "severity": "high",
      "issue": "Your body mass index is well above the healthy range.",
      "action": "Aim to lose weight gradually ..."
    }
  ]
}
```

The Angular frontend renders these under the result as colour-coded,
priority-ordered cards.

**Why it is a valid novelty:** it is deterministic and rule-based, so it needs
no extra training and is fully explainable; it converts a black-box risk label
into transparent, actionable, personalised guidance, which the referenced paper
does not provide. It is covered by unit tests in
`backend/tests/test_recommendations.py`.

> Teaching/research prototype — general wellness guidance, not medical advice.
