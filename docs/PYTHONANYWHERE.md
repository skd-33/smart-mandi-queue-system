# Deploying Smart Mandi Queue System on PythonAnywhere (Free Tier)

This guide walks through deploying the Flask + SQLite app on PythonAnywhere's free tier using SQLite on the persistent home disk.

## 1. Open a Bash Console and Clone the Repo

1. Log in to [PythonAnywhere](https://www.pythonanywhere.com/).
2. Go to the **Consoles** tab and open a new **Bash** console.
3. Clone the repository into your home directory:

```bash
git clone https://github.com/skd-33/smart-mandi-queue-system.git
cd smart-mandi-queue-system
```

*(If you want to deploy a specific branch before merging the PR, run `git checkout fixes-and-deploy`.)*

## 2. Create a Virtualenv and Install Requirements

In the same Bash console (check which Python version you prefer, e.g. `python3.12` or `python3.10`):

```bash
mkvirtualenv --python=/usr/bin/python3.12 smartmandi-venv
pip install -r requirements.txt
```

Make a note of the virtualenv path printed or check it with:

```bash
echo $VIRTUAL_ENV
```

It is typically `/home/<YOUR_USERNAME>/.virtualenvs/smartmandi-venv`.

## 3. Create the Web App

1. Go to the **Web** tab in PythonAnywhere.
2. Click **Add a new web app**.
3. On the free tier, confirm your `<YOUR_USERNAME>.pythonanywhere.com` domain and click **Next**.
4. Select **Manual configuration** (do **not** pick Flask — manual config avoids generating an extra sample file).
5. Select the same Python version you used for your virtualenv (e.g., **Python 3.12**).
6. Click **Next** to finish creating the web app.

## 4. Configure the Virtualenv and Source Code Paths

On the **Web** tab:

- **Code** section:
  - **Source code:** `/home/<YOUR_USERNAME>/smart-mandi-queue-system`
  - **Working directory:** `/home/<YOUR_USERNAME>/smart-mandi-queue-system`
- **Virtualenv** section:
  - **Enter path to a virtualenv:** `/home/<YOUR_USERNAME>/.virtualenvs/smartmandi-venv`

## 5. Set Environment Variables and Edit the WSGI File

1. On the **Web** tab, under **Code**, click the link next to **WSGI configuration file** (e.g., `/var/www/<YOUR_USERNAME>_pythonanywhere_com_wsgi.py`).
2. Replace its contents with the following (replace `<YOUR_USERNAME>`, `<YOUR_SECRET_KEY>`, and `<YOUR_ADMIN_PASSWORD>` with your real values):

```python
import os
import sys

project_home = '/home/<YOUR_USERNAME>/smart-mandi-queue-system'
if project_home not in sys.path:
    sys.path.insert(0, project_home)

# Environment variables (must be set BEFORE importing run)
os.environ['APP_ENV'] = 'production'
os.environ['SECRET_KEY'] = '<YOUR_SECRET_KEY>'
os.environ['ADMIN_PASSWORD'] = '<YOUR_ADMIN_PASSWORD>'
os.environ['DATABASE_PATH'] = '/home/<YOUR_USERNAME>/smart-mandi-queue-system/instance/smartmandi.sqlite'

from run import app as application
```

3. Click **Save**.

> **Security note:** Never commit your `SECRET_KEY` or `ADMIN_PASSWORD` to Git. Keep them only in your PythonAnywhere WSGI file (or outside the repository).

### Note on Environment Variables in Bash Consoles

Environment variables set inside the WSGI file only apply to the web app. When running `flask` CLI commands in a Bash console, export the same variables in that shell session first (see Step 6).

## 6. Initialize and Seed the Database (Once)

Return to your **Bash** console (make sure your virtualenv is active — if not, run `workon smartmandi-venv`):

```bash
cd ~/smart-mandi-queue-system
mkdir -p instance

export APP_ENV=production
export SECRET_KEY='<YOUR_SECRET_KEY>'
export ADMIN_PASSWORD='<YOUR_ADMIN_PASSWORD>'
export DATABASE_PATH="/home/<YOUR_USERNAME>/smart-mandi-queue-system/instance/smartmandi.sqlite"

flask --app app seed
```

Expected output:

```text
Admin account, centre, and slots created (no demo farmer accounts in production).
```

*(If you run it again later when users already exist, it safely prints `Database already has users; nothing changed.`)*

To create an additional real admin account directly:

```bash
flask --app app create-admin
```

## 7. Reload the Web App

1. Go back to the **Web** tab.
2. Click the green **Reload `<YOUR_USERNAME>.pythonanywhere.com`** button.
3. Open `https://<YOUR_USERNAME>.pythonanywhere.com` in your browser.
4. Log in as:
   - **Admin:** `9000000001` / `<YOUR_ADMIN_PASSWORD>`
   - **Farmers:** No demo farmer accounts are created in production. Farmers register their own accounts at `/register`.

## Troubleshooting

- **Error log:** On the **Web** tab, check the **Error log** link if the site shows "Something went wrong".
- **`RuntimeError: Set a strong SECRET_KEY...`:** Confirm `os.environ['SECRET_KEY']` is set **before** `from run import app as application` in the WSGI file.
- **Database path errors:** Ensure the `instance/` directory exists and `DATABASE_PATH` is an absolute path inside `/home/<YOUR_USERNAME>/...` so SQLite persists across reloads.

## Updating the live site later
In a Bash console: `cd ~/smart-mandi-queue-system && git pull`, then press **Reload** on the Web tab.
The database is not touched by updates (no schema changes), so existing users and bookings are kept.

## Adding the 3 demo farmers to the live site
In a Bash console (with your virtualenv active and the same environment variables as the web app):
`flask --app app seed-farmers`
It creates Manjunath Gowda (9000000002 / manjunath@123), Basavaraj Patil (9000000003 / basavaraj@123) and
Lakshmi Naik (9000000004 / lakshmi@123). Safe to run twice. These passwords are guessable: use them for the
demo only, and share the farmer login with friends rather than posting it publicly.
