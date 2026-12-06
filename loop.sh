#!/usr/bin/env bash
# Built-in Matter ColorLoop for the VARMBLIXT lamp (commissioned into matter.js as node 1).
# The lamp runs the rainbow itself; this only sends commands, then exits.
#
#   ./loop.sh start [seconds]   start rainbow, one full cycle per <seconds> (default 30)
#   ./loop.sh speed <seconds>   change speed while looping
#   ./loop.sh stop              stop looping (lamp returns to the color it had before)
#   ./loop.sh off               stop looping and turn the lamp off
#   ./loop.sh status            read live loop state from the lamp
set -euo pipefail
cd "$(dirname "$0")"

NODE_ID="${NODE_ID:-1}"
EP=1
SHELL_JS=node_modules/@matter/nodejs-shell/dist/esm/app.js
[ -f "$SHELL_JS" ] || { echo "Run 'npm install' first." >&2; exit 1; }

# Feed commands to the matter.js shell with small gaps so each one completes.
run() {
  { sleep 4; echo "nodes connect $NODE_ID"; sleep 6
    for c in "$@"; do echo "$c"; sleep 3; done
    echo exit; } | node "$SHELL_JS" 2>&1 \
    | grep -E "invoked with|Attribute value for|ERROR" || {
      echo "No response from the lamp (node $NODE_ID). Is another script using ~/.matter/shell-0?" >&2
      return 1; }
}

int() { [[ "$1" =~ ^[0-9]+$ ]] && [ "$1" -ge 1 ] && [ "$1" -le 65535 ] || {
  echo "seconds must be a whole number 1-65535, got '$1'" >&2; exit 1; }; }

loop_cmd() { # action time
  printf "commands colorcontrol colorloopset '%s' %s %s" \
    "{\"updateFlags\":{\"updateAction\":true,\"updateDirection\":true,\"updateTime\":true},\"action\":$1,\"direction\":1,\"time\":$2,\"startHue\":0,\"optionsMask\":{},\"optionsOverride\":{}}" "$NODE_ID" "$EP"
}
speed_cmd() {
  printf "commands colorcontrol colorloopset '%s' %s %s" \
    "{\"updateFlags\":{\"updateTime\":true},\"action\":0,\"direction\":1,\"time\":$1,\"startHue\":0,\"optionsMask\":{},\"optionsOverride\":{}}" "$NODE_ID" "$EP"
}
SAT="commands colorcontrol movetosaturation '{\"saturation\":254,\"transitionTime\":10,\"optionsMask\":{},\"optionsOverride\":{}}' $NODE_ID $EP"

case "${1:-}" in
  start)  int "${2:-30}"; run "commands onoff on $NODE_ID $EP" "$SAT" "$(loop_cmd 2 "${2:-30}")" ;;
  speed)  [ -n "${2:-}" ] || { echo "usage: $0 speed <seconds>" >&2; exit 1; }; int "$2"; run "$(speed_cmd "$2")" ;;
  stop)   run "$(loop_cmd 0 30)" ;;
  off)    run "$(loop_cmd 0 30)" "commands onoff off $NODE_ID $EP" ;;
  status) run "attributes colorcontrol read colorloopactive $NODE_ID $EP --remote" \
              "attributes colorcontrol read colorlooptime $NODE_ID $EP --remote" \
              "attributes colorcontrol read currenthue $NODE_ID $EP --remote" ;;
  *) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
