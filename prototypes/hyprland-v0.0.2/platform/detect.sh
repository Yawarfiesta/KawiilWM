# Pick the platform layer from /etc/os-release, or CHAACUX_PLATFORM=fedora|void.
# Everything distro-specific lives in platform/*.env so porting means adding one file.
platform_dir=$(dirname "$0")/platform
if [ -z "${CHAACUX_PLATFORM:-}" ]; then
    CHAACUX_PLATFORM=$(. /etc/os-release 2>/dev/null && echo "${ID:-unknown}")
fi
if [ ! -f "$platform_dir/$CHAACUX_PLATFORM.env" ]; then
    echo "No platform layer for '$CHAACUX_PLATFORM'; using fedora.env defaults." >&2
    CHAACUX_PLATFORM=fedora
fi
set -a
. "$platform_dir/$CHAACUX_PLATFORM.env"
set +a
export CHAACUX_PLATFORM
