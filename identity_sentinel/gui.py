import tkinter as tk
from tkinter import messagebox
import os
import main

root = tk.Tk()
root.title("Identity Sentinel")
root.geometry("400x300")

tk.Label(root, text="Email:").pack()
email_entry = tk.Entry(root)
email_entry.pack()

def create():
    try:
        id = main.create_identity(email_entry.get())
        messagebox.showinfo("Success", f"ID: {id}")
    except Exception as e:
        messagebox.showerror("Error", str(e))

tk.Button(root, text="Create Identity", command=create).pack()

tk.Label(root, text="Identity ID:").pack()
id_entry = tk.Entry(root)
id_entry.pack()
tk.Label(root, text="Usage Type:").pack()
type_entry = tk.Entry(root)
type_entry.pack()

def log():
    try:
        main.log_usage(id_entry.get(), type_entry.get())
        messagebox.showinfo("Success", "Logged!")
    except Exception as e:
        messagebox.showerror("Error", str(e))

tk.Button(root, text="Log Usage", command=log).pack()

def report():
    try:
        rep, em = main.generate_report(id_entry.get())
        main.send_email(rep, em)
        for chart in ['reports/usage_breakdown.png', 'reports/usage_over_time.png', 'reports/eco_score.png']:
            os.system(f'open {chart}')  # Use 'start' for Windows, 'xdg-open' for Linux
        messagebox.showinfo("Success", "Report Sent!")
    except Exception as e:
        messagebox.showerror("Error", str(e))

tk.Button(root, text="Generate & Send Report", command=report).pack()

root.mainloop()