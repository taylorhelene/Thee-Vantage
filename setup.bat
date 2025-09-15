@echo off
echo Setting up Identity Sentinel...
pip install iota-client cryptography matplotlib
mkdir reports
if not defined ENCRYPTION_KEY (
    python -c "from cryptography.fernet import Fernet; print('Set this in env: set ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
)
echo Setup complete. Run 'python gui.py' to start.