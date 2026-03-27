# URL Shortener — Build & Deploy Guide
**Stack**: Python FastAPI + PostgreSQL (AWS RDS) + EC2 + Vercel

---

## Project Structure

```
urlshortener/
├── backend/
│   ├── main.py          ← FastAPI app, all endpoints
│   ├── models.py        ← Database table definitions
│   ├── database.py      ← DB connection + session management
│   ├── requirements.txt ← Python dependencies
│   └── Dockerfile       ← Container definition for AWS
└── frontend/
    └── index.html       ← Single-file frontend (deploy to Vercel)
```

---

## Part 1 — Run Locally First

Before deploying anywhere, get it running on your own machine. Always do this.

### Step 1: Install PostgreSQL locally

**Mac:**
```bash
brew install postgresql@15
brew services start postgresql@15
```

**Ubuntu/Linux:**
```bash
sudo apt update && sudo apt install postgresql postgresql-contrib
sudo systemctl start postgresql
```

**Windows:** Download from https://www.postgresql.org/download/windows/

### Step 2: Create the database

```bash
psql postgres
```

Inside psql:
```sql
CREATE DATABASE urlshortener;
CREATE USER urluser WITH PASSWORD 'yourpassword';
GRANT ALL PRIVILEGES ON DATABASE urlshortener TO urluser;
\q
```

### Step 3: Set up Python environment

```bash
cd backend

# Create a virtual environment (isolated Python sandbox for this project)
python3 -m venv venv

# Activate it (Mac/Linux)
source venv/bin/activate
# Activate it (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 4: Set the DATABASE_URL environment variable

```bash
# Mac/Linux
export DATABASE_URL="postgresql://urluser:yourpassword@localhost:5432/urlshortener"

# Windows PowerShell
$env:DATABASE_URL="postgresql://urluser:yourpassword@localhost:5432/urlshortener"
```

> 💡 **Why env vars?** Never put passwords in code. Environment variables
> keep secrets out of git history. On AWS, you set them in the EC2 console.

### Step 5: Start the server

```bash
uvicorn main:app --reload
```

`--reload` auto-restarts when you save files. Great for development.

### Step 6: Test it

Open http://localhost:8000 → you should see: `{"status": "ok", ...}`

Open http://localhost:8000/docs → FastAPI auto-generates interactive API docs!
This is one of the biggest advantages of FastAPI over Flask for learning.

**Test shortening a URL:**
```bash
curl -X POST http://localhost:8000/urls \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://www.google.com"}'
```

You should get back:
```json
{"short_code": "1", "short_url": "...", "long_url": "https://www.google.com"}
```

**Test the redirect:**
```bash
curl -L http://localhost:8000/1
# Should redirect you to google.com
```

---

## Part 2 — Deploy Backend to AWS

### Overview of what we're creating:
```
Internet → EC2 Instance (FastAPI) → RDS PostgreSQL
```

EC2 = virtual machine (your server)
RDS = managed PostgreSQL (AWS handles backups, patches, etc.)

---

### Step 1: Create an AWS Account

Go to https://aws.amazon.com and sign up.
You get 12 months free tier which covers:
- EC2 t2.micro (your app server)
- RDS db.t3.micro (your database)

### Step 2: Create RDS PostgreSQL Database

1. Go to AWS Console → RDS → "Create database"
2. Choose:
   - Engine: PostgreSQL
   - Template: **Free tier**
   - DB instance identifier: `urlshortener-db`
   - Master username: `admin`
   - Master password: (choose something strong, save it)
   - DB instance class: `db.t3.micro`
   - Storage: 20 GiB (default)
   - **Public access: YES** (needed so EC2 can reach it)
3. Click "Create database" → wait ~5 minutes

4. Once created, copy the **Endpoint** (looks like):
   `urlshortener-db.abc123xyz.us-east-1.rds.amazonaws.com`

5. **Edit Security Group inbound rules:**
   - Go to the RDS instance → Security group → Edit inbound rules
   - Add rule: Type=PostgreSQL, Port=5432, Source=0.0.0.0/0
   - (In production, restrict this to your EC2's private IP only)

### Step 3: Launch an EC2 Instance

1. Go to AWS Console → EC2 → "Launch instance"
2. Choose:
   - Name: `urlshortener-server`
   - AMI: **Ubuntu Server 22.04 LTS** (Free tier eligible)
   - Instance type: **t2.micro** (Free tier)
   - Key pair: Create new → name it `urlshortener-key` → Download the `.pem` file
     **SAVE THIS FILE. You cannot download it again.**
   - Security Group → Add rules:
     - SSH: Port 22, Source: My IP
     - Custom TCP: Port 8000, Source: 0.0.0.0/0 (your API port)
3. Launch instance → wait ~1 minute

4. Copy the **Public IPv4 address** (e.g., `54.123.45.67`)

### Step 4: Connect to your EC2 instance via SSH

```bash
# Make the key file private (SSH refuses to use world-readable keys)
chmod 400 ~/Downloads/urlshortener-key.pem

# SSH into your server
ssh -i ~/Downloads/urlshortener-key.pem ubuntu@YOUR_EC2_IP
```

You're now inside your AWS server. Everything below runs on EC2.

### Step 5: Set up your server

```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Install Python and pip
sudo apt install python3-pip python3-venv -y

# Install git
sudo apt install git -y

# (Optional) Install Docker if you want the containerized approach
sudo apt install docker.io -y
sudo systemctl start docker
sudo usermod -aG docker ubuntu
```

### Step 6: Deploy your code

**Option A: Copy files directly (easiest)**
```bash
# Run this on YOUR LOCAL MACHINE (not EC2)
scp -i ~/Downloads/urlshortener-key.pem -r ./backend ubuntu@YOUR_EC2_IP:~/
```

**Option B: Use Git (recommended)**
```bash
# Push your code to GitHub first, then on EC2:
git clone https://github.com/yourusername/urlshortener.git
cd urlshortener/backend
```

### Step 7: Install dependencies and run on EC2

```bash
cd ~/backend

# Set up Python virtual env
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Set your DATABASE_URL pointing to RDS
export DATABASE_URL="postgresql://admin:YOURPASSWORD@YOUR_RDS_ENDPOINT:5432/postgres"

# Test the connection works
python3 -c "from database import engine; print('DB connected!')"

# Start the server
uvicorn main:app --host 0.0.0.0 --port 8000
```

Visit `http://YOUR_EC2_IP:8000` in your browser. Your API is live!

### Step 8: Keep the server running after you log out

Using `uvicorn` directly stops when you close SSH. Use `screen` or `systemd`:

**Quick method (screen):**
```bash
screen -S urlshortener
uvicorn main:app --host 0.0.0.0 --port 8000
# Press Ctrl+A then D to detach
# Server keeps running after you close SSH
```

**Production method (systemd service):**
```bash
sudo nano /etc/systemd/system/urlshortener.service
```

Paste:
```ini
[Unit]
Description=URL Shortener FastAPI App
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/backend
Environment="DATABASE_URL=postgresql://admin:YOURPASSWORD@YOUR_RDS_ENDPOINT:5432/postgres"
ExecStart=/home/ubuntu/backend/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable urlshortener
sudo systemctl start urlshortener
sudo systemctl status urlshortener
```

Now your API auto-starts if EC2 reboots.

---

## Part 3 — Deploy Frontend to Vercel

### Step 1: Update the API URL in index.html

Open `frontend/index.html` and find line:
```javascript
const API_BASE = "http://YOUR_EC2_IP:8000";
```

Replace with your actual EC2 IP:
```javascript
const API_BASE = "http://54.123.45.67:8000";
```

### Step 2: Deploy to Vercel

**Option A: Drag and drop (fastest)**
1. Go to https://vercel.com → Sign up with GitHub
2. Click "Add New" → Project
3. Drag your `frontend/` folder into the browser
4. Vercel deploys instantly → you get a `.vercel.app` URL

**Option B: Vercel CLI**
```bash
npm install -g vercel
cd frontend
vercel
# Follow the prompts — takes ~30 seconds
```

### Step 3: Update CORS on the backend

In `main.py`, change:
```python
allow_origins=["*"]
```
To:
```python
allow_origins=["https://your-project.vercel.app"]
```

This is more secure — only your Vercel frontend can call your API.

Restart the backend on EC2:
```bash
sudo systemctl restart urlshortener
```

---

## Part 4 — Architecture Reference

```
┌─────────────────────────────────────────────────────────────┐
│                        USER'S BROWSER                       │
│                 (served from Vercel CDN)                    │
│                      index.html                             │
└─────────────────────┬───────────────────┬───────────────────┘
                      │ POST /urls        │ GET /{code}
                      ▼                   ▼
┌─────────────────────────────────────────────────────────────┐
│                    AWS EC2 (t2.micro)                       │
│                FastAPI + Uvicorn :8000                      │
│                                                             │
│  create_short_url()          redirect_url()                 │
│  1. Validate URL             1. Query DB by short_code      │
│  2. Insert to DB             2. Check expiry                │
│  3. Base62 encode ID         3. Return 302 redirect        │
│  4. Return short URL                                        │
└─────────────────────────────┬───────────────────────────────┘
                              │ SQLAlchemy ORM
                              ▼
┌─────────────────────────────────────────────────────────────┐
│               AWS RDS PostgreSQL (db.t3.micro)              │
│                                                             │
│  urls table:                                                │
│  id | short_code | long_url | expiration_date | created_at  │
│   1 │ "1"        │ https://google.com  │ NULL │ 2026-...   │
└─────────────────────────────────────────────────────────────┘
```

---

## Common Errors & Fixes

| Error | Cause | Fix |
|-------|-------|-----|
| `Connection refused` on frontend | EC2 not running or wrong IP | SSH in, check `systemctl status urlshortener` |
| `CORS error` in browser | CORS misconfigured | Check `allow_origins` in main.py |
| `psycopg2 OperationalError` | Wrong DATABASE_URL | Check RDS endpoint, username, password |
| `422 Unprocessable Entity` | Invalid request body | Check that `long_url` is a valid URL |
| Port 8000 not reachable | EC2 Security Group | Add inbound rule for port 8000 |

---

## What You've Learned

- **REST API design** — POST to create, GET to redirect, proper HTTP status codes
- **SQLAlchemy ORM** — defining tables as Python classes, sessions, transactions
- **Base62 encoding** — converting integers to compact alphanumeric strings
- **CORS** — why browsers block cross-origin requests and how to allow them
- **Environment variables** — keeping credentials out of code
- **AWS EC2** — virtual machines, SSH, security groups
- **AWS RDS** — managed databases vs self-hosted
- **Vercel** — static frontend deployment with global CDN
- **systemd** — keeping a process running as a Linux service
- **Database indexing** — why indexing short_code makes lookups fast
- **HTTP 302 vs 301** — temporary vs permanent redirects and caching implications
