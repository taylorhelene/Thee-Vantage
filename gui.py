import tkinter as tk
from tkinter import messagebox, ttk
import os
import main  # Import main.py functions

class IdentitySentinelApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Identity Sentinel")
        self.root.geometry("400x400")
        self.root.configure(bg='white')

        # Styling
        self.style = ttk.Style()
        self.style.configure('TButton', font=('Arial', 10))
        self.style.configure('TLabel', font=('Arial', 10), background='white')

        # Email Input
        ttk.Label(root, text="Email for Identity:").pack(pady=5)
        self.email_entry = ttk.Entry(root)
        self.email_entry.pack(pady=5)

        # Create Button
        ttk.Button(root, text="Create Identity", command=self.create_identity).pack(pady=10)

        # Identity Selection
        ttk.Label(root, text="Select Identity:").pack(pady=5)
        self.id_var = tk.StringVar()
        self.id_dropdown = ttk.Combobox(root, textvariable=self.id_var, state='readonly')
        self.id_dropdown.pack(pady=5)
        self.update_id_dropdown()

        # Usage Type
        ttk.Label(root, text="Usage Type (e.g., login, verify):").pack(pady=5)
        self.type_entry = ttk.Entry(root)
        self.type_entry.pack(pady=5)

        # Log Button
        ttk.Button(root, text="Log Usage", command=self.log_usage).pack(pady=10)

        # Report Button
        ttk.Button(root, text="Generate & Send Report", command=self.generate_report).pack(pady=10)

        # Status
        ttk.Label(root, text="Status:").pack(pady=5)
        self.status_text = tk.Text(root, height=4, width=40)
        self.status_text.pack(pady=5)
        self.status_text.insert(tk.END, "Ready")
        self.status_text.config(state='disabled')

    def update_id_dropdown(self):
        identities = main.load_identities()
        self.id_dropdown['values'] = list(identities.keys())
        if identities:
            self.id_var.set(list(identities.keys())[0])

    def create_identity(self):
        try:
            email = self.email_entry.get()
            id = main.create_identity(email)
            self.update_id_dropdown()
            self.status_text.config(state='normal')
            self.status_text.delete(1.0, tk.END)
            self.status_text.insert(tk.END, f"Created ID: {id[:10]}...")
            self.status_text.config(state='disabled')
            messagebox.showinfo("Success", f"Identity created: {id[:10]}...")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def log_usage(self):
        try:
            id = self.id_var.get()
            typ = self.type_entry.get()
            if not typ:
                raise ValueError("Enter usage type")
            main.log_usage(id, typ)
            self.status_text.config(state='normal')
            self.status_text.delete(1.0, tk.END)
            self.status_text.insert(tk.END, f"Logged: {typ}")
            self.status_text.config(state='disabled')
            messagebox.showinfo("Success", "Usage logged")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def generate_report(self):
        try:
            id = self.id_var.get()
            report, email, charts = main.generate_report(id)
            main.send_email(report, email, charts)
            # Display charts
            for chart in charts:
                os.system(f'open {chart}')  # Mac; use 'start' for Windows
            self.status_text.config(state='normal')
            self.status_text.delete(1.0, tk.END)
            self.status_text.insert(tk.END, report)
            self.status_text.config(state='disabled')
            messagebox.showinfo("Success", "Report sent and charts displayed")
        except Exception as e:
            messagebox.showerror("Error", str(e))

if __name__ == '__main__':
    root = tk.Tk()
    app = IdentitySentinelApp(root)
    root.mainloop()