@echo off
cd /d "%~dp0"
echo === Saving the new work to GitHub in separate commits ===
git checkout -B feature/php-api-docker
git rm -q --ignore-unmatch .github/workflows/ci.yml

git add php-api
git commit -m "Add PHP backend API gateway with unit tests and Dockerfile"

git add frontend
git commit -m "Add frontend Dockerfile and nginx proxy, enable live backend on any host"

git add backend
git commit -m "Add backend .dockerignore and structure checks for new files"

git add compose.yaml .env.example docker_start.bat docker_stop.bat
git commit -m "Add single-command Docker Compose stack"

git add .github
git commit -m "Split CI into backend, frontend and integration E2E workflows"

git add -A
git commit -m "Document Docker, CI workflows and AWS EC2 deployment"

git push -u origin feature/php-api-docker
git checkout main
git merge --no-ff feature/php-api-docker -m "Merge feature/php-api-docker: PHP API, Docker Compose and CI"
git push origin main
echo.
echo Done. Open the Actions tab of the repository on GitHub to see the checks.
pause
