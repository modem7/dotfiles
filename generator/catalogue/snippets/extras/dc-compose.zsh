# Docker Compose helpers (stack/service names are optional arguments)
dcup() { docker compose --project-directory "${DC_PROJECT_DIR}" up -d --remove-orphans "$@"; }
dcdown() { docker compose --project-directory "${DC_PROJECT_DIR}" down "$@"; }
dcpull() { docker compose --project-directory "${DC_PROJECT_DIR}" pull "$@"; }
dclogs() { docker compose --project-directory "${DC_PROJECT_DIR}" logs -f --tail=100 "$@"; }
