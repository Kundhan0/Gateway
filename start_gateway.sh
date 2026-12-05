cat <<'EOF' > /home/kundhan/Projects/Gateway/start_gateway.sh
#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1
echo "======================================================="
echo "  Smart AI Gateway & Quota Manager"
echo "  Frontend + Backend on http://127.0.0.1:8000"
echo "======================================================="
./.venv/bin/python backend.py
EOF
chmod +x /home/kundhan/Projects/Gateway/start_gateway.sh