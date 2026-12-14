#!/bin/bash
cd "$(dirname "$0")"
export PORT="${PORT:-8080}"
echo "Starting Clinic Daily Token Web App on http://localhost:${PORT}"
echo "Admin Portal: http://localhost:${PORT}/admin (Default: admin / clinic2026)"
python3 app.py
