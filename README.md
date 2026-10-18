# ⚡ Smart AI Gateway & Quota Manager

A high-performance local AI gateway and telemetry dashboard that pools multiple API keys across Google AI Studio (Gemini), OpenRouter, Groq, and NVIDIA NIM with automatic failover, category-based routing, and live quota management.

---

## 🌟 Key Features

* **Multi-Key Pooling:** Pool up to 6+ Google Gemini keys (yielding 9,000+ free requests/day with 1M context) and multiple OpenRouter keys.
* **Auto-Fallback & Cooldowns:** Seamlessly falls back to the next key or provider when rate-limited.
* **Interactive Web Dashboard:** Modern React telemetry UI at `http://127.0.0.1:8000` with live token counters and balance trackers.
* **1-Click Key Management:** Add, test, verify, and delete API keys directly through the UI or `.env`.
* **OpenAI & Anthropic Compatible:** Works out-of-the-box with Claude Desktop, Cursor, Open WebUI, and custom LLM scripts via `/v1/messages` and `/v1/chat/completions`.

---

## 🚀 Quick Start

### 1. Clone & Setup
```bash
git clone https://github.com/your-username/smart-ai-gateway.git
cd smart-ai-gateway
```

### 2. Configure Environment Keys
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Open `.env` and add your API keys (e.g. Google Gemini, OpenRouter, Groq).

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the Gateway
On Windows:
Double-click `start_gateway.bat` or run:
```bash
python backend.py
```
Open your browser at **`http://127.0.0.1:8000`**.

---

## 🔒 Security Note
Never commit your `.env` file to any public or private repository. The repository includes a preconfigured `.gitignore` that prevents your secret keys from ever being tracked.
"# Gateway" 
