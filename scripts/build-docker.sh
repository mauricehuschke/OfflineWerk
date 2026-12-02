#!/usr/bin/env bash
# Host launcher only. Image building and Linux prerequisites live in the builder.
set -euo pipefail

usage() {
    cat <<'HELP'
OfflineWerk in einer lokalen Linux-Docker-Engine bauen.

  bash scripts/build-docker.sh [--target pc-amd64|raspberrypi-arm64]
                              [--action build|check|plan]
                              [--debian-image debian:trixie-slim]
                              [--update-trust /path/public-trust.json]
                              [--runtime-sources /path/runtime-sources]

  --plan    Nur Hostplan: kein Docker-Aufruf, kein Netzwerk, keine Dateien.
  --check   Builder bauen und seine Voraussetzungen prüfen; kein ISO/IMG-Build.
  --help    Diese Hilfe.
  --update-trust     Geprüfte öffentliche Update-Policy nur lesend einbinden.
  --runtime-sources Korrespondierende Quellen mit receipt.json nur lesend einbinden.

Standard: --target pc-amd64 --action build. Die Docker-Serverarchitektur muss
zum Ziel passen. TCP-/SSH-Daemons und stille Cross-Builds werden nicht verwendet.
Ergebnisse: dist/docker/<run_id>/download; Protokoll daneben: build.log.
HELP
}

fail() { printf 'OfflineWerk: %s\n' "$*" >&2; exit 2; }
print_command() { printf '+ '; printf '%q ' "$@"; printf '\n'; }
capture_command() { print_command "$@" >&2; "$@"; }
command_failed() {
    local code=$1 phase=$2
    printf 'OfflineWerk: %s fehlgeschlagen (Exitcode %s). Kein erfolgreicher Distributionsbuild gemeldet.\n' "$phase" "$code" >&2
    exit "$code"
}
set_action() {
    if [[ -n "$explicit_action" && "$explicit_action" != "$1" ]]; then
        fail 'Widersprüchliche Aktionen; nur build, check oder plan wählen.'
    fi
    explicit_action=$1
    action=$1
}
require_value() { [[ $# -ge 2 && -n "$2" ]] || fail "Wert für $1 fehlt."; }

target=pc-amd64
action=build
explicit_action=
debian_image=${DEBIAN_IMAGE:-debian:trixie-slim}
update_trust=
runtime_sources=
while [[ $# -gt 0 ]]; do
    case "$1" in
        --target) require_value "$@"; target=$2; shift 2 ;;
        --target=*) target=${1#*=}; shift ;;
        --action) require_value "$@"; set_action "$2"; shift 2 ;;
        --action=*) set_action "${1#*=}"; shift ;;
        --debian-image) require_value "$@"; debian_image=$2; shift 2 ;;
        --debian-image=*) debian_image=${1#*=}; shift ;;
        --update-trust) require_value "$@"; update_trust=$2; shift 2 ;;
        --update-trust=*) update_trust=${1#*=}; shift ;;
        --runtime-sources) require_value "$@"; runtime_sources=$2; shift 2 ;;
        --runtime-sources=*) runtime_sources=${1#*=}; shift ;;
        --plan) set_action plan; shift ;;
        --check) set_action check; shift ;;
        --help|-h) usage; exit 0 ;;
        *) fail "Unbekannter Parameter: $1. Hilfe: --help" ;;
    esac
done
case "$target" in
    pc-amd64) expected_arch=amd64 ;;
    raspberrypi-arm64) expected_arch=arm64 ;;
    *) fail 'Unbekanntes Ziel; pc-amd64 oder raspberrypi-arm64 wählen.' ;;
esac
case "$action" in build|check|plan) ;; *) fail 'Unbekannte Aktion; build, check oder plan wählen.' ;; esac
[[ "$debian_image" =~ ^[A-Za-z0-9][A-Za-z0-9._/:@-]*$ ]] || fail 'Ungültige Debian-Image-Referenz.'

project_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
compose_file="$project_dir/docker-compose.build.yml"
[[ -f "$compose_file" ]] || fail "Compose-Datei fehlt: $compose_file"
output_dir="$project_dir/dist/docker"
run_suffix=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')
[[ "$run_suffix" =~ ^[a-f0-9]{16}$ ]] || fail 'Eindeutige Laufkennung konnte nicht erzeugt werden.'
run_id="$(date -u +%Y%m%dT%H%M%SZ)-$target-$run_suffix"
image_tag="offlinewerk-builder:$target"
container_name="offlinewerk-build-$run_id"

export BUILD_TARGET="$target" DEBIAN_IMAGE="$debian_image"
export OFFLINEWERK_TARGET="$target" OFFLINEWERK_RUN_ID="$run_id"
export OFFLINEWERK_DOCKER_PLATFORM="linux/$expected_arch"
export OFFLINEWERK_HOST_UID= OFFLINEWERK_HOST_GID= OFFLINEWERK_BUILDER_IMAGE_ID=
if [[ "$(uname -s)" == Linux ]]; then
    OFFLINEWERK_HOST_UID=$(id -u)
    OFFLINEWERK_HOST_GID=$(id -g)
    if [[ "$OFFLINEWERK_HOST_UID" == 0 && "${SUDO_UID:-}" =~ ^[0-9]+$ && "${SUDO_GID:-}" =~ ^[0-9]+$ ]]; then
        OFFLINEWERK_HOST_UID=$SUDO_UID
        OFFLINEWERK_HOST_GID=$SUDO_GID
    fi
fi

compose=(docker compose --project-name offlinewerk-build --project-directory "$project_dir" --file "$compose_file")
build_command=("${compose[@]}" build --pull builder)
image_command=(docker image inspect "$image_tag" --format '{{.Id}} {{.Os}} {{.Architecture}}')
mount_arguments=()
builder_arguments=("$action")
if [[ -n "$update_trust" ]]; then
    [[ "$update_trust" != *:* && "$update_trust" != *$'\n'* && "$update_trust" != *$'\r'* ]] || fail 'Nicht unterstützter Update-Policy-Pfad.'
    [[ "$update_trust" == /* ]] || update_trust="$PWD/$update_trust"
    if [[ "$action" != plan ]]; then
        [[ -f "$update_trust" && -r "$update_trust" && ! -L "$update_trust" ]] || fail 'Die öffentliche Update-Policy muss eine lesbare reguläre Datei sein.'
        update_trust="$(cd -- "$(dirname -- "$update_trust")" && pwd -P)/$(basename -- "$update_trust")"
    fi
    mount_arguments+=(--volume "$update_trust:/inputs/components-trust.json:ro")
    builder_arguments+=(--update-trust /inputs/components-trust.json)
fi
if [[ -n "$runtime_sources" ]]; then
    [[ "$runtime_sources" != *:* && "$runtime_sources" != *$'\n'* && "$runtime_sources" != *$'\r'* ]] || fail 'Nicht unterstützter Runtime-Quellpfad.'
    [[ "$runtime_sources" == /* ]] || runtime_sources="$PWD/$runtime_sources"
    if [[ "$action" != plan ]]; then
        [[ -d "$runtime_sources" && ! -L "$runtime_sources" && -f "$runtime_sources/receipt.json" && ! -L "$runtime_sources/receipt.json" ]] || fail 'Runtime-Quellen benötigen ein Verzeichnis mit regulärer receipt.json.'
        runtime_sources=$(cd -- "$runtime_sources" && pwd -P)
    fi
    mount_arguments+=(--volume "$runtime_sources:/inputs/runtime-sources:ro")
    builder_arguments+=(--runtime-sources /inputs/runtime-sources)
fi
run_command=("${compose[@]}" run --rm --no-deps --name "$container_name" "${mount_arguments[@]}" builder "${builder_arguments[@]}")

printf 'OfflineWerk · Ziel %s · Aktion %s\n' "$target" "$action"
printf 'Laufkennung: %s\nArbeitsvolume: offlinewerk-build-%s-work\n' "$run_id" "$target"
printf 'Ausgabe: %s/%s/download\nProtokoll: %s/%s/build.log\n' "$output_dir" "$run_id" "$output_dir" "$run_id"
if [[ "$action" == plan ]]; then
    printf 'Nur Hostplan; Docker und die Linux-Buildvoraussetzungen wurden nicht geprüft.\n'
    printf 'BUILD_TARGET=%s DEBIAN_IMAGE=%s OFFLINEWERK_DOCKER_PLATFORM=%s\n' "$BUILD_TARGET" "$DEBIAN_IMAGE" "$OFFLINEWERK_DOCKER_PLATFORM"
    print_command "${build_command[@]}"
    print_command "${image_command[@]}"
    print_command "${run_command[@]}"
    exit 0
fi

command -v docker >/dev/null 2>&1 || fail 'Docker CLI fehlt. Docker mit Compose-v2-Plugin installieren; --plan funktioniert ohne Docker.'

# Match Docker's documented precedence: explicit context wins over DOCKER_HOST.
# Freeze a configured default context for this child process; do not change it.
if [[ -n "${DOCKER_CONTEXT:-}" ]]; then
    docker_context=$DOCKER_CONTEXT
elif [[ -n "${DOCKER_HOST:-}" ]]; then
    docker_context=
    endpoint=$DOCKER_HOST
else
    if docker_context=$(capture_command docker context show); then :; else code=$?; command_failed "$code" 'Docker-Kontextprüfung'; fi
    [[ -n "$docker_context" ]] || fail 'Docker meldet keinen aktiven Kontext.'
    export DOCKER_CONTEXT="$docker_context"
fi
if [[ -n "$docker_context" ]]; then
    [[ "$docker_context" =~ ^[A-Za-z0-9][A-Za-z0-9_.+-]*$ ]] || fail 'Nicht unterstützter Docker-Kontextname.'
    if endpoint=$(capture_command docker context inspect "$docker_context" --format '{{.Endpoints.docker.Host}}'); then :; else code=$?; command_failed "$code" 'Docker-Endpunktprüfung'; fi
fi
case "$endpoint" in
    unix:///*|npipe:////./pipe/*) ;;
    *) fail 'Ein lokaler Docker-Socket ist erforderlich. TCP-/SSH-Kontexte können den lokalen Projektordner nicht verlässlich einbinden; lokalen Linux-/Docker-Desktop-Kontext auswählen.' ;;
esac
if server=$(capture_command docker version --format '{{.Server.Os}} {{.Server.Arch}}'); then :; else code=$?; command_failed "$code" 'Docker-Serverprüfung'; fi
[[ -n "$server" && "$server" != *$'\n'* ]] || fail 'Docker liefert keine eindeutige Serverarchitektur.'
read -r server_os server_arch extra <<< "$server"
[[ "$server_os" == linux && -z "${extra:-}" ]] || fail 'Eine Linux-Docker-Engine ist erforderlich; bei Docker Desktop auf Linux-Container wechseln.'
case "$server_arch" in x86_64) server_arch=amd64 ;; aarch64) server_arch=arm64 ;; esac
[[ "$server_arch" == "$expected_arch" ]] || fail "Ziel $target benötigt einen nativen $expected_arch-Docker-Server; erkannt: $server_arch. Cross-Build/Emulation ist nicht freigegeben."
if capture_command docker compose version; then :; else code=$?; command_failed "$code" 'Docker-Compose-v2-Prüfung'; fi

# Only real runs create the output bind source; previous runs and volumes stay.
mkdir -p -- "$output_dir"
[[ ! -e "$output_dir/$run_id" ]] || fail 'Die erzeugte Laufkennung existiert bereits; erneut starten.'
print_command "${build_command[@]}"
if "${build_command[@]}"; then :; else code=$?; command_failed "$code" 'Builder-Image-Build'; fi
if image_info=$(capture_command "${image_command[@]}"); then :; else code=$?; command_failed "$code" 'Builder-Image-Prüfung'; fi
[[ -n "$image_info" && "$image_info" != *$'\n'* ]] || fail 'Docker liefert keine eindeutigen Builder-Image-Metadaten.'
read -r image_id image_os image_arch extra <<< "$image_info"
[[ "$image_id" =~ ^sha256:[a-f0-9]{64}$ && "$image_os" == linux && "$image_arch" == "$expected_arch" && -z "${extra:-}" ]] || fail 'Das gebaute Builder-Image besitzt keine eindeutige ID oder eine unpassende Architektur.'
export OFFLINEWERK_BUILDER_IMAGE_ID="$image_id"
printf 'Gezielter Abbruch bei Bedarf: docker stop %s\n' "$container_name"
print_command "${run_command[@]}"
if "${run_command[@]}"; then :; else code=$?; command_failed "$code" "Containeraktion $action (Protokoll: $output_dir/$run_id/build.log)"; fi
if [[ "$action" == check ]]; then
    printf 'Voraussetzungsprüfung abgeschlossen. Kein Distributionsabbild gebaut. Protokoll: %s/%s/build.log\n' "$output_dir" "$run_id"
else
    printf 'Containeraktion build erfolgreich beendet. Buildbericht und Artefakte: %s/%s/download\n' "$output_dir" "$run_id"
fi
