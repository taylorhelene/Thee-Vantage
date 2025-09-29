import json
import os
import base64
import datetime
from cryptography.fernet import Fernet
from lib.iota_sdk_ffi import GraphQlClient
import matplotlib.pyplot as plt
from collections import Counter
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import uuid

# GraphQlClient unused but kept for import consistency
client = GraphQlClient.new_devnet()

# Encryption setup
def get_encryption_key():
    key = os.environ.get('ENCRYPTION_KEY')
    if not key:
        raise ValueError("Set ENCRYPTION_KEY in environment")
    return key.encode()

STORAGE_FILE = 'identities.json'
cipher = Fernet(get_encryption_key())

def load_identities():
    if os.path.exists(STORAGE_FILE):
        with open(STORAGE_FILE, 'r') as f:
            data = json.load(f)
        for id_data in data.values():
            id_data['id_key'] = cipher.decrypt(base64.urlsafe_b64decode(id_data['id_key'])).decode()
        return data
    return {}

def save_identities(identities):
    encrypted_data = {k: v.copy() for k, v in identities.items()}
    for id_data in encrypted_data.values():
        id_data['id_key'] = base64.urlsafe_b64encode(cipher.encrypt(id_data['id_key'].encode())).decode()
    with open(STORAGE_FILE, 'w') as f:
        json.dump(encrypted_data, f)

def create_identity(owner_email):
    """Create a new identity with a random ID."""
    identities = load_identities()
    id_key = str(uuid.uuid4())
    identity_id = f"rms1{base64.urlsafe_b64encode(id_key.encode()).decode()[:64]}"  # Pseudo-address
    data = {'identity': identity_id, 'owner': owner_email, 'created': str(datetime.datetime.now())}
    try:
        json.dumps(data)
    except TypeError as e:
        print(f"Error: Data not JSON serializable: {e}")
        raise ValueError(f"Data not JSON serializable: {e}")
    # Store creation event as a usage
    identities[identity_id] = {'id_key': id_key, 'email': owner_email, 'usages': [data]}
    save_identities(identities)
    print(f"Identity created: {identity_id}")
    return identity_id

def log_usage(identity_id, usage_type='login'):
    """Log identity usage in identities.json."""
    identities = load_identities()
    if identity_id not in identities:
        raise ValueError("Identity not found")
    data = {'timestamp': str(datetime.datetime.now()), 'type': usage_type}
    try:
        json.dumps(data)
    except TypeError as e:
        print(f"Error: Data not JSON serializable: {e}")
        raise ValueError(f"Data not JSON serializable: {e}")
    identities[identity_id].setdefault('usages', []).append(data)
    save_identities(identities)
    print(f"Usage logged: {usage_type} at {data['timestamp']}")

def generate_report(identity_id):
    """Generate report with charts."""
    identities = load_identities()
    email = identities.get(identity_id, {}).get('email')
    if not email:
        raise ValueError("Identity not found")

    usages = identities.get(identity_id, {}).get('usages', [])
    start = datetime.datetime.now() - datetime.timedelta(days=7)
    filtered_usages = [
        u for u in usages 
        if u.get('timestamp') and datetime.datetime.fromisoformat(u['timestamp']) >= start
    ]

    if not filtered_usages:
        return "No usages this week.", email

    count = len(filtered_usages)
    types = Counter(u['type'] for u in filtered_usages)
    days = Counter(datetime.datetime.fromisoformat(u['timestamp']).date() for u in filtered_usages)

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

if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == '--report':
        id = sys.argv[2]
        try:
            report, email = generate_report(id)
            send_email(report, email)
        except Exception as e:
            print(f"Error in automated report: {e}")
        sys.exit(0)
    cli_menu()