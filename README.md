# Pharma Cold-Chain Data Warehouse

Data Analytics and Warehousing (CSE 609), Fall 2026, IBA Karachi.

Airflow loads the source files into PostgreSQL (bronze, silver, gold). Grafana shows the
data engineering dashboards and the Phase 1 BI dashboard. Power BI shows Phases 2 and 3.

| Phase | Data mart | Refreshes |
|---|---|---|
| 1 | Sales and demand | R3, R4 |
| 2 | Inventory and expiry | R5, R6 |
| 3 | Cold chain and traceability | R7, R8 |

## Run

Place the 7 source CSV files in `data/source/` (they are not included here).

```bash
docker compose up -d --build
```

Airflow: http://localhost:8080  
Grafana: http://localhost:3000

Trigger `sdi_00_data_generator` with `{"refresh_id": "R0"}` for the history, then R1 to R8
in order. Wait for each run to finish before starting the next.

## Folders

| Folder | Contents |
|---|---|
| `dags` | Airflow DAGs |
| `src` | ingestion, validation, transformation and export code |
| `sql` | table definitions, loads, indexes and views |
| `grafana` | dashboards |
| `powerbi` | Phase 2 and Phase 3 dashboards |
| `docs` | reports and workbooks |

## Phase 1 demo video

https://youtu.be/4zfcwfCU-Rk

Group members are listed in [MEMBERS.md](MEMBERS.md).
