# Swiss broker review

This Swiss edition uses the packaged Swiss market list from [upstream](https://github.com/gary23w/f-ck_data_brokers/tree/c82d0b5c53557398b7f4d986609a3677a59303d0).
The command line works offline. It has no send function, inbox access, global queue or automatic submissions.
It does not read or encrypt existing upstream profiles. Keep those files separate.

## Start on Windows

Use a current Python 3 installation and PowerShell in this folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "cryptography>=44"
.\.venv\Scripts\python.exe fuck_data_brokers.py list
.\.venv\Scripts\python.exe fuck_data_brokers.py dashboard
```

On macOS or Linux use python3 to create the environment and .venv/bin/python to run it.
The directory shows market evidence and a destination for each provider. Confirm the current contact on the official website.
A market match does not establish that a provider holds your data.

## Check before contacting a provider

Use the same Python executable and script with the arguments below. Replace local with a key from list.
Use one vault per person under a separate OS account.

| Arguments | Purpose |
|---|---|
| report local mail-clue | Record a lead from existing mail. Check the sender and privacy notice first. |
| check local present --days 30 | Record a listing after matching more than a name. Enter an optional public URL without tracking parameters. |
| draft local --language de --kind access | Confirm the destination by typing its key. Supply only one relevant email. Copy the text manually after review. |
| report local held | Record a positive response from the provider. |
| draft local --language fr --kind suppression | Request a marketing block. |
| draft local --language it --kind deletion | Request deletion. |
| report local deleted-claimed | Record a deletion statement independently of listing checks. |
| check local absent | Record the result of a repeat visit. Use uncertain for a failed lookup. |
| interval local 90 | Change the period from the last check. |
| due | Show checks due now. No background job runs. |
| dashboard | Show all independent observations, draft counts and due dates. |
| history local | Review observations and optionally reveal drafts. |

Other report values include unknown, no-match and blocked. A no-match can apply only to the email checked.
Use an existing contact or address you know the broker already has. Do not group work and private email addresses.
For a private database, ask for access before requesting removal. Use official identity checks for CRIF and D&B.
See [Swiss regulator guidance](https://www.edoeb.admin.ch/en/knowing-and-asserting-my-rights).

The first change creates ~/.broker-review-ch/records.enc. Choose a unique passphrase of at least 14 characters.
Keep a secure backup and save the passphrase separately. There is no password recovery.
The application protects the vault with scrypt and AES-GCM. Terminal history, screen recordings, clipboard and sent mail are outside its protection.
Use a private terminal. Never paste identity documents. The program displays drafts before the vault closes. Check for save errors.

## Tests

From the project root, set PYTHONPATH to src and run
`python -m unittest discover -s tests -p "test_swiss*.py"`.
The original MIT licence applies. The upstream policy describes the original program.
