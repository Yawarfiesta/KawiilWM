#!/usr/bin/env bash
# Niri Background Transition Daemon using `swww`
# Requires: niri, swww, jq

# Start swww daemon if not running
swww query || swww-daemon &

# Map Niri workspaces (Realms) to your generated panoramic images
declare -A REALM_BGS
REALM_BGS[1]="/path/to/your/heavens_moebius.jpg"
REALM_BGS[2]="/path/to/your/earth_transitional.jpg"
REALM_BGS[3]="/path/to/your/xibalba_druillet.jpg"

# Function to change background with a smooth wipe/crossfade
change_bg() {
    local ws_id=$1
    local bg_image=${REALM_BGS[$ws_id]}

    if [[ -f "$bg_image" ]]; then
        # Use swww for a smooth transition.
        # Adjust --transition-type (wipe, crossfade, outer, etc.)
        swww img "$bg_image" \
            --transition-type crossfade \
            --transition-step 90 \
            --transition-fps 60
    fi
}

# Listen to Niri's IPC event stream for workspace changes
niri msg --json event-stream | while read -r line; do
    # Check if the event is a workspace activation
    if echo "$line" | jq -e 'has("WorkspaceActivated")' > /dev/null; then
        # Extract the workspace ID (assuming ID 1=Heavens, 2=Earth, 3=Xibalba)
        WS_ID=$(echo "$line" | jq '.WorkspaceActivated.id')

        # Trigger the background change
        change_bg "$WS_ID"
    fi
done
