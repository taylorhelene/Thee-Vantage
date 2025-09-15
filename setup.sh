#!/bin/bash
echo "Setting up Identity Sentinel..."
pip install iota-client cryptography matplotlib
mkdir -p reports
# Generate encryption key if not set
if [ -z "$ENCRYPTION_KEY" ]; then
    python -c "from cryptography.fernet import Fernet; print('Set this in env: export ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
fi
echo "Setup complete. Run 'python gui.py' to start."