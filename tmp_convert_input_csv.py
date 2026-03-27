import csv

raw_emails = [
    ## add email addresses for testing
]

output_path = "emails.csv"

with open(output_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["email"])  # header
    for email in raw_emails:
        writer.writerow([email])

print(f"Saved to {output_path}")