# ⚡ Smart AI Gateway & Quota Manager

A high-performance local AI gateway and telemetry dashboard that pools multiple API keys across Google AI Studio (Gemini), OpenRouter, Groq, and NVIDIA NIM with automatic failover, category-based routing, and live quota management.

---

## 🌟 Key Features

* **Multi-Key Pooling:** Pool multiple Google Gemini keys (`GOOGLE_AI_KEY_*`) and OpenRouter keys (`OPENROUTER_API_KEY_*`), plus Groq and NVIDIA NIM.
* **Auto-Fallback & Cooldowns:** Seamlessly falls back to the next key or provider when rate-limited.
* **Interactive Web Dashboard:** Modern React telemetry UI at `http://127.0.0.1:8000` with live token counters, model/category selection, and balance trackers.
* **1-Click Key Management:** Add, test, verify, and delete API keys directly through the UI or `.env`.
* **OpenAI & Anthropic Compatible:** Works out-of-the-box with Claude Code (CLI), Claude Desktop, Cursor, Open WebUI, and custom LLM scripts via `/v1/messages` and `/v1/chat/completions`.

---

## 1. Installation (Common Setup)

### Step 1: Clone the Repository

```bash
git clone https://github.com/Kundhan0/Gateway.git
cd Gateway
```

### Step 2: Configure `.env`

Create a `.env` file in the `Gateway` folder (copy from `.env.example` if present, or create a new `.env` file) and add your API keys:

```env
# Google AI Studio (pooled automatically by prefix)
GOOGLE_AI_KEY_1=your_gemini_key_1
GOOGLE_AI_KEY_2=your_gemini_key_2

# OpenRouter (pooled automatically by prefix)
OPENROUTER_API_KEY_1=your_openrouter_key_1

# Optional providers & port
GROQ_API_KEY=your_groq_key
NVIDIA_API_KEY=your_nvidia_key
PORT=8000
```

> **Dashboard UI:** Once the server starts, open **`http://127.0.0.1:8000`** in your browser to verify keys and switch the active provider/model.

---

## 2. Windows Setup & Connection

### A. Install Dependencies & Run Gateway

```powershell
pip install -r requirements.txt
```

Start the Gateway by double-clicking **`start_gateway.bat`** or running:

```powershell
python backend.py
```

#### Optional: Auto-Start on Windows Login
Run `install_startup.ps1` in PowerShell (update the folder path inside the script if your repo is in a different location) to create a Windows Startup shortcut for `start_gateway.bat`.

---

### B. Connect Claude Code (Terminal) on Windows

1. **Install Node.js `>= 22`** from [nodejs.org](https://nodejs.org/) and install Claude Code:
   ```powershell
   npm install -g @anthropic-ai/claude-code
   claude --version
   ```
2. **Connect Permanently (`%USERPROFILE%\.claude\settings.json`):**
   Create or update `C:\Users\<YOUR_USERNAME>\.claude\settings.json`:
   ```json
   {
     "env": {
       "ANTHROPIC_BASE_URL": "http://127.0.0.1:8000",
       "ANTHROPIC_AUTH_TOKEN": "local-gateway"
     }
   }
   ```
   *(Or for a single PowerShell session only:)*
   ```powershell
   $env:ANTHROPIC_BASE_URL = "http://127.0.0.1:8000"
   $env:ANTHROPIC_AUTH_TOKEN = "local-gateway"
   claude
   ```
3. **Run in any project:**
   ```powershell
   cd C:\path\to\your\project
   claude
   ```

---

### C. Connect Claude Desktop App on Windows (or macOS)

1. Ensure the Gateway is running at `http://127.0.0.1:8000`.
2. Open **Claude Desktop** and sign out of your `claude.ai` account if signed in.
3. Enable Developer Mode in the top menu:
   **Help → Troubleshooting → Enable Developer Mode** *(the app will restart)*.
4. Open **Developer → Configure third-party inference**.
5. Enter:
   * **Base URL / Endpoint:** `http://127.0.0.1:8000` *(do not append `/v1/messages`)*
   * **API Key / Auth Token:** `local-gateway` *(any non-empty value)*
   * **Auth Scheme (if asked):** `Bearer` or `x-api-key`
6. Save and start chatting. Active model routing is managed from `http://127.0.0.1:8000`.

---

## 3. Linux Setup & Connection

> Note: `start_gateway.bat` and `install_startup.ps1` are Windows scripts. On Linux, use **`start_gateway.sh`** (with `.venv`) and `systemd` below.

### A. Install Dependencies & Run Gateway

```bash
chmod 600 .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the Gateway using **`start_gateway.sh`** or directly with Python:

```bash
chmod +x start_gateway.sh
./start_gateway.sh
```

*(Or run `./.venv/bin/python backend.py` directly.)*

#### Permanent Auto-Start on Linux (`systemd --user`)

Create a user service so the Gateway runs automatically in the background across terminals and reboots:

```bash
mkdir -p ~/.config/systemd/user
cat <<'EOF' > ~/.config/systemd/user/gateway.service
[Unit]
Description=Smart AI Gateway & Quota Manager
After=network-online.target

[Service]
Type=simple
WorkingDirectory=/home/kundhan/Projects/Gateway
ExecStart=/home/kundhan/Projects/Gateway/.venv/bin/python /home/kundhan/Projects/Gateway/backend.py
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
EOF
```

*(Replace `/home/kundhan/Projects/Gateway` with your actual repo path if different.)*

Enable and start the service:

```bash
systemctl --user daemon-reload
systemctl --user enable --now gateway.service
```

Service management commands:
* **Status:** `systemctl --user status gateway.service`
* **Live logs:** `journalctl --user -u gateway.service -f`
* **Restart (after editing `.env`):** `systemctl --user restart gateway.service`
* **Stop & disable:** `systemctl --user disable --now gateway.service`

---

### B. Install & Connect Claude Code (Terminal) on Linux

1. **Install Node.js `>= 22` & set a user-writable `npm` prefix** (avoids `/usr/local` `EACCES` errors and outdated distro/snap Node versions):
   ```bash
   mkdir -p ~/.npm-global ~/.local/node
   npm config set prefix '~/.npm-global'
   echo 'export PATH="$HOME/.npm-global/bin:$HOME/.local/node/bin:$PATH"' >> ~/.bashrc
   source ~/.bashrc
   ```
   *(If `node -v` is below `v22`, download Node 22 LTS from [nodejs.org](https://nodejs.org/dist/latest-v22.x/) and extract it into `~/.local/node` with `--strip-components=1`.)*

2. **Install Claude Code:**
   ```bash
   npm install -g @anthropic-ai/claude-code
   claude --version
   ```

3. **Connect Permanently (`~/.claude/settings.json`):**
   ```bash
   mkdir -p ~/.claude
   cat <<'EOF' > ~/.claude/settings.json
   {
     "env": {
       "ANTHROPIC_BASE_URL": "http://127.0.0.1:8000",
       "ANTHROPIC_AUTH_TOKEN": "local-gateway"
     }
   }
   EOF
   ```
   *(Or for a single terminal session only:)*
   ```bash
   export ANTHROPIC_BASE_URL="http://127.0.0.1:8000"
   export ANTHROPIC_AUTH_TOKEN="local-gateway"
   claude
   ```

4. **Using `claude` in the Terminal:**
   ```bash
   cd /path/to/your/project
   claude
   ```
   * **CLI shortcuts:**
     * `claude "explain this codebase"` — start with an initial prompt
     * `claude -p "summarize main.py"` — one-off prompt (prints and exits)
     * `claude -c` — continue the most recent conversation
     * `claude -r` — pick a past conversation to resume
   * **Slash commands inside a session:**
     * `/status` — verify the active API base URL (`http://127.0.0.1:8000`)
     * `/clear` — reset conversation context
     * `/compact` — summarize older messages to save context
     * `/help` — list all commands and keybindings
     * `/exit` — exit Claude Code
   * **Switch models:** Open **`http://127.0.0.1:8000`** in your browser to change providers/models anytime without restarting `claude`.

---

### C. Claude Desktop on Linux

Anthropic does not publish an official Linux build of the **Claude Desktop** GUI app (it is officially available for **macOS and Windows**). On Linux:
* Use **Claude Code CLI** in your terminal (recommended, configured above), or
* If connecting from a Windows/macOS Claude Desktop client over SSH port-forwarding (`ssh -L 8000:127.0.0.1:8000 user@linux-host`), follow the **Windows/macOS Claude Desktop** steps above using `http://127.0.0.1:8000`.

---

## 4. Other Clients (Cursor, Open WebUI, SDKs)

| Client Type | Base URL | Endpoint | API Key |
| :--- | :--- | :--- | :--- |
| **Anthropic SDK / Claude Code** | `http://127.0.0.1:8000` | `POST /v1/messages` | `local-gateway` |
| **Anthropic Token Counter** | `http://127.0.0.1:8000` | `POST /v1/messages/count_tokens` | `local-gateway` |
| **OpenAI SDK / Cursor / Open WebUI** | `http://127.0.0.1:8000/v1` | `POST /v1/chat/completions` | `local-gateway` |

*(Any non-empty API key works; the Gateway authenticates upstream using the keys configured in `.env`.)*

---

## 🔒 Security Note

Never commit your `.env` file to any public or private repository. The repository includes a preconfigured `.gitignore` that prevents your secret keys from ever being tracked.
