#!/bin/bash
# CipherEmbed — Quick Launch Script
# Author: Ankush Rawat

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Activate virtual environment
source venv/bin/activate 2>/dev/null || {
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
}

# Install dependencies
pip install -r requirements.txt -q

# Launch
python3 app.py "$@"
