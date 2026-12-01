# Foundry CEMS System

CEMS simulator (OPC UA server) -> OPC UA client collector -> SQLite -> Streamlit dashboard

## Run order
1. Backfill 30 days of history:      python -m simulator.generate_history
2. Start the live CEMS simulator:    python -m simulator.opcua_server
3. Start the collector (our system): python -m system.main
4. Start the dashboard:              streamlit run dashboard/app.py