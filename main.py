import json
import os
import base64
import datetime
from iota_client import Client
from cryptography.fernet import Fernet
import matplotlib.pyplot as plt
from collections import Counter
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import smtplib

# Initialize IOTA client
client = Client(node='https://api.testnet.shimmer.network')

# Encryption for secure storage
def get_encryption_key():
    key = os.environ.get('ENCRYPTION_KEY')
    if not key:
        raise ValueError("Set ENCRYPTION_KEY in environment. Run: export ENCRYPTION_KEY=$(python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')")
    return key.encode()

STORAGE_FILE = 'identities.json'
cipher = Fernet(get_encryption_key())

def load_identities():
    """Load identities from JSON, decrypt seeds."""
    if os.path.exists(STORAGE_FILE):
        with open(STORAGE_FILE, 'r') as f:
            data = json.load(f)
        for id_data in data.values():
            id_data['seed'] = cipher.decrypt(base64.urlsafe_b64decode(id_data['seed'])).decode()
        return data
    return {}

def save_identities(identities):
    """Save identities to JSON, encrypt seeds."""
    encrypted_data = {k: v.copy() for k, v in identities.items()}
    for id_data in encrypted_data.values():
        id_data['seed'] = base64.urlsafe_b64encode(cipher.encrypt(id_data['seed'].encode())).decode()
    with open(STORAGE_FILE, 'w') as f:
        json.dump(encrypted_data, f, indent=2)

def create_identity(owner_email):
    """Create a new identity and publish to tangle."""
    if not owner_email or '@' not in owner_email:
        raise ValueError("Invalid email")
    identities = load_identities()
    seed = client.generate_mnemonic()  # Generate 24-word seed
    identity_id = client.get_address(seed)[0]  # Bech32 address
    # Publish to tangle
    message = client.message(index='IDENTITY_INIT', data={'identity': identity_id, 'owner': owner_email, 'created': str(datetime.datetime.now())})
    print(f"Identity created: {identity_id}, Message ID: {message['message_id']}")
    identities[identity_id] = {'seed': seed, 'email': owner_email}
    save_identities(identities)
    return identity_id

def log_usage(identity_id, usage_type='login'):
    """Log identity usage to tangle."""
    identities = load_identities()
    if identity_id not in identities:
        raise ValueError("Unknown identity")
    tag = f'IDENTITY:{identity_id}'
    data = {'timestamp': str(datetime.datetime.now()), 'type': usage_type}
    message = client.message(index=tag, data=data)
    print(f"Usage logged: {usage_type}, Message ID: {message['message_id']}")
    return message['message_id']

def generate_report(identity_id):
    """Generate usage report and charts."""
    identities = load_identities()
    email = identities.get(identity_id, {}).get('email')
    if not email:
        raise ValueError("Identity not found")

    # Query tangle
    tag = f'IDENTITY:{identity_id}'
    messages = client.find_messages(indexation_keys=[tag])
    start = datetime.datetime.now() - datetime.timedelta(days=7)
    usages = [msg['message']['payload']['indexation'][0]['data']
              for msg in messages
              if 'indexation' in msg['message']['payload']
              and datetime.datetime.fromisoformat(json.loads(bytes(msg['message']['payload']['indexation'][0]['data']).decode())['timestamp']) >= start]

    if not usages:
        return "No usages this week.", email, []

    # Decode JSON data
    usages = [json.loads(bytes(u).decode()) for u in usages]
    count = len(usages)
    types = Counter(u['type'] for u in usages)
    days = Counter(datetime.datetime.fromisoformat(u['timestamp']).date() for u in usages)

    # Charts
    charts = []
    # Bar Chart: Usage Types
    plt.figure(figsize=(6, 4))
    plt.bar(types.keys(), types.values(), color='skyblue')
    plt.title('Usage Breakdown by Type')
    plt.xlabel('Type')
    plt.ylabel('Count')
    plt.savefig('usage_breakdown.png')
    plt.close()
    charts.append('usage_breakdown.png')

    # Line Chart: Daily Usage
    sorted_days = sorted(days.keys())
    plt.figure(figsize=(6, 4))
    plt.plot([d.strftime('%Y-%m-%d') for d in sorted_days], [days[d] for d in sorted_days], marker='o', color='green')
    plt.title('Usage Over Week')
    plt.xlabel('Date')
    plt.ylabel('Count')
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig('usage_over_time.png')
    plt.close()
    charts.append('usage_over_time.png')

    # Pie Chart: Eco-Score
    eco_saved = count * 0.0001  # IOTA vs. Ethereum (~0.0001 kWh/tx)
    plt.figure(figsize=(6, 4))
    plt.pie([eco_saved, count * 0.1], labels=['IOTA Saved', 'If Ethereum'], autopct='%1.1f%%', colors=['lightgreen', 'salmon'])
    plt.title('Eco-Impact (kWh)')
    plt.savefig('eco_score.png')
    plt.close()
    charts.append('eco_score.png')

    # Text Report
    report = f"Weekly Report for {identity_id[:10]}...\nTotal Uses: {count}\nTypes: {dict(types)}\nEco-Saved: ~{eco_saved:.4f} kWh"
    return report, email, charts

def send_email(report, email, charts):
    """Send report with chart attachments."""
    msg = MIMEMultipart()
    msg['From'] = os.environ['SMTP_FROM']
    msg['To'] = email
    msg['Subject'] = 'Identity Sentinel Weekly Report'
    msg.attach(MIMEText(report, 'plain'))

    for chart in charts:
        with open(chart, 'rb') as f:
            img = MIMEImage(f.read())
            img.add_header('Content-ID', f'<{chart}>')
            msg.attach(img)

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(os.environ['SMTP_FROM'], os.environ['SMTP_PASS'])
        server.send_message(msg)
        server.quit()
        print("Email sent!")
    except Exception as e:
        raise ValueError(f"Email failed: {str(e)}")

def cli_menu():
    """Command-line interface."""
    while True:
        print("\nIdentity Sentinel")
        print("1. Create Identity")
        print("2. Log Usage")
        print("3. Generate & Send Report")
        print("4. Exit")
        choice = input("Choose: ")
        try:
            if choice == '1':
                email = input("Email: ")
                id = create_identity(email)
                print(f"Identity: {id}")
            elif choice == '2':
                id = input("Identity ID: ")
                typ = input("Usage Type (e.g., login, verify): ")
                log_usage(id, typ)
            elif choice == '3':
                id = input("Identity ID: ")
                report, email, charts = generate_report(id)
                send_email(report, email, charts)
                print(report)
            elif choice == '4':
                break
            else:
                print("Invalid choice")
        except Exception as e:
            print(f"Error: {str(e)}")

if __name__ == '__main__':
    cli_menu()