import json
import os
import base64
import datetime
from iota_client import IotaClient
from cryptography.fernet import Fernet
import matplotlib.pyplot as plt
from collections import Counter
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import smtplib

# Initialize IOTA client
client = IotaClient(nodes=['https://api.testnet.shimmer.network'])

# Encryption setup
def get_encryption_key():
    key = os.environ.get('ENCRYPTION_KEY')
    if not key:
        raise ValueError("Set ENCRYPTION_KEY in environment variables")
    return key.encode()

cipher = Fernet(get_encryption_key())
STORAGE_FILE = 'identities.json'

def load_identities():
    if os.path.exists(STORAGE_FILE):
        with open(STORAGE_FILE, 'r') as f:
            data = json.load(f)
        for id_data in data.values():
            id_data['seed'] = cipher.decrypt(base64.urlsafe_b64decode(id_data['seed'])).decode()
        return data
    return {}

def save_identities(identities):
    encrypted_data = {k: v.copy() for k, v in identities.items()}
    for id_data in encrypted_data.values():
        id_data['seed'] = base64.urlsafe_b64encode(cipher.encrypt(id_data['seed'].encode())).decode()
    with open(STORAGE_FILE, 'w') as f:
        json.dump(encrypted_data, f)

def create_identity(owner_email):
    identities = load_identities()
    seed = client.generate_mnemonic()  # Generate 24-word seed
    identity_id = client.get_bech32_address(seed)
    message = client.message(data={'identity': identity_id, 'owner': owner_email, 'created': str(datetime.datetime.now())})
    identities[identity_id] = {'seed': seed, 'email': owner_email}
    save_identities(identities)
    print(f"Identity created: {identity_id}")
    return identity_id

def log_usage(identity_id, usage_type='login'):
    tag = f'IDENTITY:{identity_id}'
    data = {'timestamp': str(datetime.datetime.now()), 'type': usage_type}
    try:
        client.message(index=tag, data=data)
        print(f"Usage logged: {usage_type} at {data['timestamp']}")
    except Exception as e:
        print(f"Failed to log usage: {e}")
        raise

def generate_report(identity_id):
    identities = load_identities()
    email = identities.get(identity_id, {}).get('email')
    if not email:
        raise ValueError("Identity not found")

    tag = f'IDENTITY:{identity_id}'
    try:
        messages = client.find_messages(indexes=[tag])
    except Exception as e:
        print(f"Failed to query tangle: {e}")
        raise

    start = datetime.datetime.now() - datetime.timedelta(days=7)
    usages = [msg['payload']['data'] for msg in messages if 'data' in msg['payload'] and datetime.datetime.fromisoformat(msg['payload']['data']['timestamp']) >= start]

    if not usages:
        return "No usages this week.", email

    count = len(usages)
    types = Counter(u['type'] for u in usages)
    days = Counter(datetime.datetime.fromisoformat(u['timestamp']).date() for u in usages)
    eco_saved = count * 0.0001  # Arbitrary kWh saved vs. Ethereum

    # Bar Chart: Usage Types
    plt.figure(figsize=(6, 4))
    plt.bar(types.keys(), types.values(), color='green')
    plt.title('Usage Breakdown by Type')
    plt.xlabel('Type')
    plt.ylabel('Count')
    plt.savefig('reports/usage_breakdown.png')
    plt.close()

    # Line Chart: Usage Over Time
    sorted_days = sorted(days.keys())
    plt.figure(figsize=(6, 4))
    plt.plot(sorted_days, [days[d] for d in sorted_days], marker='o', color='blue')
    plt.title('Usage Over Week')
    plt.xlabel('Date')
    plt.ylabel('Count')
    plt.savefig('reports/usage_over_time.png')
    plt.close()

    # Pie Chart: Eco-Score
    plt.figure(figsize=(6, 4))
    plt.pie([eco_saved, count * 0.1], labels=['Saved (IOTA)', 'If Ethereum'], autopct='%1.1f%%', colors=['lightgreen', 'lightcoral'])
    plt.title('Eco-Impact')
    plt.savefig('reports/eco_score.png')
    plt.close()

    report = f"Weekly Report for {identity_id}\nTotal Uses: {count}\nTypes: {dict(types)}\nEco Saved: ~{eco_saved} kWh"
    return report, email

def send_email(report, email):
    msg = MIMEMultipart()
    msg['From'] = os.environ['SMTP_FROM']
    msg['To'] = email
    msg['Subject'] = 'Weekly Identity Report'
    msg.attach(MIMEText(report, 'plain'))

    charts = ['reports/usage_breakdown.png', 'reports/usage_over_time.png', 'reports/eco_score.png']
    for chart in charts:
        try:
            with open(chart, 'rb') as f:
                img = MIMEImage(f.read())
                img.add_header('Content-ID', f'<{chart}>')
                msg.attach(img)
        except FileNotFoundError:
            print(f"Chart {chart} not found")

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(os.environ['SMTP_FROM'], os.environ['SMTP_PASS'])
        server.send_message(msg)
        server.quit()
        print("Email sent!")
    except Exception as e:
        print(f"Email failed: {e}")
        raise

def cli_menu():
    while True:
        print("\n1. Create Identity\n2. Log Usage\n3. Generate & Send Report\n4. Exit")
        choice = input("Choose: ")
        try:
            if choice == '1':
                email = input("Email: ")
                create_identity(email)
            elif choice == '2':
                id = input("Identity ID: ")
                typ = input("Usage Type: ")
                log_usage(id, typ)
            elif choice == '3':
                id = input("Identity ID: ")
                report, email = generate_report(id)
                send_email(report, email)
            elif choice == '4':
                break
            else:
                print("Invalid choice")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == '__main__':
    cli_menu()