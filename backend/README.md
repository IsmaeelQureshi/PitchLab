# PostgreSQL setup

For rankings and match histories, [create the Python environment](../README.md#run-locally), then run these commands from the project root.

```sh
unset PITCHLAB_DATABASE_URL
.venv/bin/python -m pip install pgserver==0.1.4
sh backend/local_db.sh start
.venv/bin/python -m backend.database
```

Already have a development database? Set `PITCHLAB_DATABASE_URL` and run only the last command.

## Import matches

Run `.venv/bin/python -m backend.ingest` to load the full catalog. The first download uses several GB. Rerun to resume an interrupted import.
