#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
bin=$(.venv/bin/python -c 'import importlib.util, pathlib; print(pathlib.Path(importlib.util.find_spec("pgserver").origin).parent/"pginstall/bin")')
data="$PWD/.pgdata"
case "${1:-start}" in
  start)
    if [ ! -f "$data/PG_VERSION" ]; then
      "$bin/initdb" -D "$data" -U pitchlab --encoding=UTF8 --locale=C --auth-local=trust --auth-host=reject
    fi
    if ! "$bin/pg_ctl" -D "$data" status >/dev/null; then
      "$bin/pg_ctl" -D "$data" -l "$data/server.log" -o "-c listen_addresses='' -k '$data'" start
    fi ;;
  stop) "$bin/pg_ctl" -D "$data" stop ;;
  *) exit 2 ;;
esac
