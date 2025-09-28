import json
import os
import base64
import datetime
import time
from cryptography.fernet import Fernet
from iota_sdk import Client, SecretManager, Utils, utf8_to_hex
import matplotlib.pyplot as plt
from collections import Counter
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage

# Initialize IOTA client with multiple nodes
NODES = ['https://api.testnet.shimmer.network', 'https://api.testnet.iotaledger.net']
client = Client(nodes=NODES)

# Encryption setup
def get_encryption_key():
    key = os.environ.get('ENCRYPTION_KEY')
    if not key:
        raise ValueError("Set ENCRYPTION_KEY in environment")
    return key.encode()

STORAGE_FILE = 'identities.json'
cipher = Fernet(get_encryption_key())

def check_node_health():
    """Check if at least one node is healthy."""
    for node in NODES:
        try:
            response = client.get_health(node)
            if response:  # get_health returns True for healthy nodes
                print(f"Node {node} is healthy")
                return True
        except Exception as e:
            print(f"Node {node} unavailable: {e}")
    return False

def load_identities():
    if os.path.exists(STORAGE_FILE):
        with open(STORAGE_FILE, 'r') as f:
            data = json.load(f)
        for id_data in data.values():
            id_data['mnemonic'] = cipher.decrypt(base64.urlsafe_b64decode(id_data['mnemonic'])).decode()
        return data
    return {}

def save_identities(identities):
    encrypted_data = {k: v.copy() for k, v in identities.items()}
    for id_data in encrypted_data.values():
        id_data['mnemonic'] = base64.urlsafe_b64encode(cipher.encrypt(id_data['mnemonic'].encode())).decode()
    with open(STORAGE_FILE, 'w') as f:
        json.dump(encrypted_data, f)

def create_identity(owner_email):
    """Create a new identity using SecretManager with generated mnemonic."""
    if not check_node_health():
        raise ValueError("No healthy nodes available, please try again later")
    
    identities = load_identities()
    mnemonic = Utils.generate_mnemonic()
    secret_manager = SecretManager({"mnemonic": mnemonic})
    try:
        addresses = secret_manager.generate_ed25519_addresses(0, 0, 1)
        identity_id = addresses[0]
    except Exception as e:
        print(f"Error in generate_ed25519_addresses: {e}")
        raise ValueError(f"Failed to generate address: {e}")
    # Publish to tangle with retries
    tag = 'IDENTITY_INIT'
    data = {'identity': identity_id, 'owner': owner_email, 'created': str(datetime.datetime.now())}
    try:
        json.dumps(data)  # Ensure JSON serializable
    except TypeError as e:
        print(f"Error: Data not JSON serializable: {e}")
        raise ValueError(f"Data not JSON serializable: {e}")
    tag_bytes = utf8_to_hex(tag)
    data_bytes = f"0x{json.dumps(data).encode('utf-8').hex()}"
    print(f"Posting block with tag: {tag_bytes}, data: {data_bytes}")
    for attempt in range(3):
        try:
            block_id = client.build_and_post_block(secret_manager=None, tag=tag_bytes, data=data_bytes)
            print(f"Block published: {block_id}")
            break
        except Exception as e:
            print(f"Attempt {attempt + 1} failed: {e}")
            if attempt == 2:
                raise ValueError(f"Failed to publish block after 3 attempts: {e}")
            time.sleep(5)  # Wait before retry
    identities[identity_id] = {'mnemonic': mnemonic, 'email': owner_email}
    save_identities(identities)
    print(f"Identity created: {identity_id}")
    return identity_id

def log_usage(identity_id, usage_type='login'):
    """Log identity usage as a tagged data block."""
    if not check_node_health():
        raise ValueError("No healthy nodes available, please try again later")
    
    tag = f'IDENTITY:{identity_id}'
    data = {'timestamp': str(datetime.datetime.now()), 'type': usage_type}
    try:
        json.dumps(data)  # Ensure JSON serializable
    except TypeError as e:
        print(f"Error: Data not JSON serializable: {e}")
        raise ValueError(f"Data not JSON serializable: {e}")
    tag_bytes = utf8_to_hex(tag)
    data_bytes = f"0x{json.dumps(data).encode('utf-8').hex()}"
    print(f"Posting block with tag: {tag_bytes}, data: {data_bytes}")
    for attempt in range(3):
        try:
            block_id = client.build_and_post_block(secret_manager=None, tag=tag_bytes, data=data_bytes)
            print(f"Usage logged: {usage_type} at {data['timestamp']}, block_id: {block_id}")
            break
        except Exception as e:
            print(f"Attempt {attempt + 1} failed: {e}")
            if attempt == 2:
                raise ValueError(f"Failed to log usage after 3 attempts: {e}")
            time.sleep(5)  # Wait before retry

def generate_report(identity_id):
    """Generate report with charts."""
    if not check_node_health():
        raise ValueError("No healthy nodes available, please try again later")
    
    identities = load_identities()
    email = identities.get(identity_id, {}).get('email')
    if not email:
        raise ValueError("Identity not found")

    tag = f'IDENTITY:{identity_id}'
    tag_bytes = utf8_to_hex(tag)
    try:
        messages = client.get_messages_by_index(tag_bytes)
    except Exception as e:
        print(f"Error querying messages: {e}")
        raise ValueError(f"Failed to query messages: {e}")

    start = datetime.datetime.now() - datetime.timedelta(days=7)
    usages = []
    for msg in messages:
        if 'payload' in msg and msg['payload'].get('type') == 5:
            data_hex = msg['payload']['data']
            try:
                # Remove '0x' prefix if present
                if data_hex.startswith('0x'):
                    data_hex = data_hex[2:]
                data_str = bytes.fromhex(data_hex).decode('utf-8')
                usage = json.loads(data_str)
                ts = datetime.datetime.fromisoformat(usage['timestamp'])
                if ts >= start:
                    usages.append(usage)
            except (json.JSONDecodeError, ValueError) as e:
                print(f"Error decoding message data: {e}")
                continue

    if not usages:
        return "No usages this week.", email

    count = len(usages)
    types = Counter(u['type'] for u in usages)
    days = Counter(ts.date() for ts in [datetime.datetime.fromisoformat(u['timestamp']) for u in usages])

    os.makedirs('reports', exist_ok=True)
    plt.figure()
    plt.bar(types.keys(), types.values(), color='#4CAF50')
    plt.title('Usage Breakdown')
    plt.xlabel('Usage Type')
    plt.ylabel('Count')
    plt.savefig('reports/usage_breakdown.png')
    plt.close()

    sorted_days = sorted(days.keys())
    plt.figure()
    plt.plot(sorted_days, [days[d] for d in sorted_days], color='#2196F3')
    plt.title('Usage Over Week')
    plt.xlabel('Date')
    plt.ylabel('Usage Count')
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig('reports/usage_over_time.png')
    plt.close()

    eco_saved = count * 0.0001
    plt.figure()
    plt.pie([eco_saved, count * 0.1], labels=['Saved (IOTA)', 'If Ethereum'], autopct='%1.1f%%', colors=['#4CAF50', '#F44336'])
    plt.title('Eco-Impact')
    plt.savefig('reports/eco_score.png')
    plt.close()

    report = f"Weekly Report for {identity_id}\nTotal Uses: {count}\nTypes: {dict(types)}\nEco Saved: ~{eco_saved} kWh"
    return report, email

def send_email(report, email):
    """Send report with chart attachments."""
    msg = MIMEMultipart()
    msg['From'] = os.environ['SMTP_FROM']
    msg['To'] = email
    msg['Subject'] = 'Weekly Identity Report'
    msg.attach(MIMEText(report, 'plain'))

    for chart in ['reports/usage_breakdown.png', 'reports/usage_over_time.png', 'reports/eco_score.png']:
        try:
            with open(chart, 'rb') as f:
                img = MIMEImage(f.read())
                img.add_header('Content-ID', f'<{os.path.basename(chart)}>')
                msg.attach(img)
        except FileNotFoundError:
            print(f"Chart {chart} not found, skipping attachment")
            continue

    import smtplib
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(os.environ['SMTP_FROM'], os.environ['SMTP_PASS'])
        server.send_message(msg)
        server.quit()
        print("Email sent!")
    except smtplib.SMTPException as e:
        print(f"Failed to send email: {e}")
        raise

def cli_menu():
    while True:
        print("\n1. Create Identity\n2. Log Usage\n3. Generate & Send Report\n4. Exit")
        choice = input("Choose: ")
        if choice == '1':
            email = input("Email: ")
            try:
                print(create_identity(email))
            except Exception as e:
                print(f"Error creating identity: {e}")
        elif choice == '2':
            id = input("Identity ID: ")
            typ = input("Usage Type: ")
            try:
                log_usage(id, typ)
            except Exception as e:
                print(f"Error logging usage: {e}")
        elif choice == '3':
            id = input("Identity ID: ")
            try:
                report, email = generate_report(id)
                send_email(report, email)
            except Exception as e:
                print(f"Error generating/sending report: {e}")
        elif choice == '4':
            break

import sys
if len(sys.argv) > 1 and sys.argv[1] == '--report':
    id = sys.argv[2]
    try:
        report, email = generate_report(id)
        send_email(report, email)
    except Exception as e:
        print(f"Error in automated report: {e}")
    sys.exit(0)

if __name__ == '__main__':
    cli_menu()