import json
import base64
from datetime import datetime
from cryptography.fernet import Fernet
import os
from dotenv import load_dotenv

load_dotenv()  # For env vars like SMTP

from iota_sdk import Client

# Initialize IOTA client for Shimmer testnet
client = Client({'nodes': ['https://api.testnet.shimmer.network']})

# Encryption key (generate once)
def get_encryption_key():
    key = os.environ.get('ENCRYPTION_KEY')
    if not key:
        key = Fernet.generate_key().decode()
        print(f"Set in .env: ENCRYPTION_KEY={key}")
        with open('.env', 'a') as f:
            f.write(f'ENCRYPTION_KEY={key}\n')
    return key.encode()

STORAGE_FILE = 'identities.json'
cipher = Fernet(get_encryption_key())

def load_identities():
    if os.path.exists(STORAGE_FILE):
        with open(STORAGE_FILE, 'r') as f:
            data = json.load(f)
        # Decrypt mnemonics
        for id_data in data.values():
            id_data['mnemonic'] = cipher.decrypt(base64.urlsafe_b64decode(id_data['mnemonic'])).decode()
        return data
    return {}

def save_identities(identities):
    # Encrypt mnemonics before saving
    encrypted_data = {k: v.copy() for k, v in identities.items()}
    for id_data in encrypted_data.values():
        id_data['mnemonic'] = base64.urlsafe_b64encode(cipher.encrypt(id_data['mnemonic'].encode())).decode()
    with open(STORAGE_FILE, 'w') as f:
        json.dump(encrypted_data, f)

def create_identity(owner_email):
    identities = load_identities()
    # Generate mnemonic
    mnemonic = Mnemonic.generate()
    # Derive seed and address (Shimmer HRP: 'rms')
    seed = Ed25519Seed.from_mnemonic(mnemonic)
    identity_id = seed.public().to_bech32_hrp('rms')
    # Publish initial message
    tag = f'IDENTITY:{identity_id}'
    data = {'identity': identity_id, 'owner': owner_email, 'created': str(datetime.now())}
    block = (client.message_builder()
             .index(tag)
             .data(json.dumps(data).encode())
             .finish()
             .build())
    client.post_block(block)
    print(f"Identity created: {identity_id} (Mnemonic: {mnemonic[:50]}...)")  # Truncate for security
    identities[identity_id] = {'mnemonic': mnemonic, 'email': owner_email}
    save_identities(identities)
    return identity_id