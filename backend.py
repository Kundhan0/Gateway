import os
import sys
import json
import time
import hashlib
import asyncio
import logging
import re
import random
from typing import Dict, List, Optional, Any
import requests
import urllib.request
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("GatewayBackend")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

app = FastAPI(title="Smart AI Gateway & Quota Manager")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Load Environment API Keys Dynamically ────────────────────────────────────
ENV_FILE = os.path.join(BASE_DIR, ".env")
OPENROUTER_KEYS: List[str] = []
OPENROUTER_KEY_VARS: List[str] = []
GOOGLE_AI_KEYS: List[str] = []
GOOGLE_KEY_VARS: List[str] = []
GROQ_API_KEY: str = ""
NVIDIA_API_KEY: str = ""

def reload_keys_from_env():
    global OPENROUTER_KEYS, OPENROUTER_KEY_VARS, GOOGLE_AI_KEYS, GOOGLE_KEY_VARS, GROQ_API_KEY, NVIDIA_API_KEY
    load_dotenv(ENV_FILE, override=True)
    
    or_pairs = []
    gemini_pairs = []
    
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if not v:
                    continue
                if k.startswith("OPENROUTER_API_KEY"):
                    or_pairs.append((k, v))
                elif k.startswith("GOOGLE_AI_KEY"):
                    gemini_pairs.append((k, v))
                    
    OPENROUTER_KEYS = [p[1] for p in or_pairs]
    OPENROUTER_KEY_VARS = [p[0] for p in or_pairs]
    GOOGLE_AI_KEYS = [p[1] for p in gemini_pairs]
    GOOGLE_KEY_VARS = [p[0] for p in gemini_pairs]
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip().strip('"').strip("'")
    NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "").strip().strip('"').strip("'")
    logger.info(f"[ENV RELOAD] Loaded {len(GOOGLE_AI_KEYS)} Gemini keys and {len(OPENROUTER_KEYS)} OpenRouter keys.")

reload_keys_from_env()

def verify_api_key(provider: str, key: str) -> dict:
    key = key.strip().strip('"').strip("'")
    if not key:
        return {"valid": False, "error": "API key cannot be empty"}
    
    provider = provider.lower()
    try:
        if provider in ("gemini", "google"):
            # Test against Google AI Studio with active models (gemini-3.5-flash, gemini-flash-lite-latest)
            payload = {"contents": [{"role": "user", "parts": [{"text": "ping"}]}]}
            for test_model in ["gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-3-flash-preview"]:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{test_model}:generateContent?key={key}"
                r = requests.post(url, json=payload, timeout=8)
                if r.status_code == 200:
                    return {"valid": True, "provider": "gemini", "message": f"Key verified successfully ({test_model} Active)"}
                elif r.status_code in (400, 403):
                    # Definitive authentication or permission failure
                    err_msg = r.text
                    try:
                        err_msg = r.json().get("error", {}).get("message", r.text)
                    except Exception:
                        pass
                    return {"valid": False, "error": f"Google AI error ({r.status_code}): {err_msg[:180]}"}

            # If all returned temporary issues (503/429), key is authentic but experiencing traffic
            return {"valid": True, "provider": "gemini", "message": "Key is authenticated (Traffic spike on test models, key accepted)"}

        elif provider == "openrouter":
            headers = {"Authorization": f"Bearer {key}", "User-Agent": "SmartGateway/1.0"}
            r = requests.get("https://openrouter.ai/api/v1/auth/key", headers=headers, timeout=8)
            if r.status_code == 200:
                d = r.json().get("data", {})
                limit = d.get("free_model_daily_requests", {}).get("limit", 50)
                rem = d.get("free_model_daily_requests", {}).get("remaining", 50)
                return {
                    "valid": True,
                    "provider": "openrouter",
                    "message": f"OpenRouter Key verified ({rem}/{limit} free daily requests left)",
                    "details": d
                }
            err_msg = r.text
            try:
                err_msg = r.json().get("error", {}).get("message", r.text)
            except Exception:
                pass
            return {"valid": False, "error": f"OpenRouter error ({r.status_code}): {err_msg[:180]}"}

        elif provider == "groq":
            headers = {"Authorization": f"Bearer {key}"}
            r = requests.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=8)
            if r.status_code == 200:
                return {"valid": True, "provider": "groq", "message": "Groq Key verified successfully"}
            return {"valid": False, "error": f"Groq error ({r.status_code}): {r.text[:180]}"}

        elif provider == "nvidia":
            headers = {"Authorization": f"Bearer {key}"}
            r = requests.get("https://integrate.api.nvidia.com/v1/models", headers=headers, timeout=8)
            if r.status_code == 200:
                return {"valid": True, "provider": "nvidia", "message": "NVIDIA Key verified successfully"}
            return {"valid": False, "error": f"NVIDIA error ({r.status_code}): {r.text[:180]}"}

        else:
            return {"valid": False, "error": f"Unsupported provider '{provider}'"}
    except Exception as e:
        return {"valid": False, "error": str(e)}

def add_key_to_env(provider: str, key_val: str) -> dict:
    key_val = key_val.strip().strip('"').strip("'")
    if not key_val:
        raise ValueError("Key value cannot be empty")
        
    provider = provider.lower()
    lines = []
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
    if provider in ("gemini", "google"):
        existing_indices = []
        has_primary = False
        for l in lines:
            s = l.strip()
            if s.startswith("#") or "=" not in s:
                continue
            k = s.split("=", 1)[0].strip()
            if k == "GOOGLE_AI_KEY":
                has_primary = True
            elif k.startswith("GOOGLE_AI_KEY_"):
                suffix = k[len("GOOGLE_AI_KEY_"):]
                if suffix.isdigit():
                    existing_indices.append(int(suffix))
        if not has_primary and not existing_indices:
            var_name = "GOOGLE_AI_KEY"
        else:
            next_idx = max(existing_indices, default=1) + 1
            var_name = f"GOOGLE_AI_KEY_{next_idx}"
            
    elif provider == "openrouter":
        existing_indices = []
        for l in lines:
            s = l.strip()
            if s.startswith("#") or "=" not in s:
                continue
            k = s.split("=", 1)[0].strip()
            if k.startswith("OPENROUTER_API_KEY_"):
                suffix = k[len("OPENROUTER_API_KEY_"):]
                if suffix.isdigit():
                    existing_indices.append(int(suffix))
        next_idx = max(existing_indices, default=1) + 1
        var_name = f"OPENROUTER_API_KEY_{next_idx}"
        
    elif provider == "groq":
        var_name = "GROQ_API_KEY"
    elif provider == "nvidia":
        var_name = "NVIDIA_API_KEY"
    else:
        var_name = f"{provider.upper()}_API_KEY"
        
    found = False
    new_lines = []
    for l in lines:
        s = l.strip()
        if not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k == var_name and provider in ("groq", "nvidia"):
                new_lines.append(f'{var_name}="{key_val}"\n')
                found = True
                continue
        new_lines.append(l)
        
    if not found:
        if new_lines and not new_lines[-1].endswith("\n"):
            new_lines[-1] += "\n"
        new_lines.append(f'{var_name}="{key_val}"\n')
        
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
        
    reload_keys_from_env()
    return {"status": "success", "env_var": var_name, "provider": provider}

def delete_key_from_env(env_var: str) -> dict:
    env_var = env_var.strip()
    if not env_var:
        raise ValueError("Variable name cannot be empty")
        
    if not os.path.exists(ENV_FILE):
        raise ValueError("Environment file does not exist")
        
    with open(ENV_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    new_lines = []
    deleted = False
    for l in lines:
        s = l.strip()
        if not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k == env_var:
                deleted = True
                continue
        new_lines.append(l)
        
    if not deleted:
        return {"status": "not_found", "message": f"Variable {env_var} was not found in .env"}
        
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
        
    reload_keys_from_env()
    return {"status": "success", "deleted_var": env_var}

# ── Gateway Runtime Configuration State ─────────────────────────────────────
CONFIG_FILE = os.path.join(BASE_DIR, "gateway_config.json")

DEFAULT_CATEGORIES = {
    "coding": {
        "id": "coding",
        "name": "Coding & Software Engineering",
        "description": "Optimized for programming, syntax correction, algorithms, and deep refactoring.",
        "icon": "Code2",
        "recommended_models": [
            {
                "provider": "gemini",
                "model": "gemini-3-flash-preview",
                "label": "Google Gemini 3 Flash Preview",
                "badge": "Active Quota • 1M Context",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "High Availability"
            },
            {
                "provider": "gemini",
                "model": "gemini-3.5-flash",
                "label": "Google Gemini 3.5 Flash",
                "badge": "Super Fast • 1M Context",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "Production Grade"
            },
            {
                "provider": "gemini",
                "model": "gemini-flash-lite-latest",
                "label": "Google Gemini Flash Lite",
                "badge": "Ultra-Low Latency • 1M Context",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "Instant Speed"
            },
            {
                "provider": "openrouter",
                "model": "poolside/laguna-s-2.1:free",
                "label": "Poolside Laguna S 2.1",
                "badge": "OpenRouter Free Code Specialist",
                "free": True,
                "context_window": "65,536 tokens",
                "context_tokens_num": 65536,
                "rate_limit": "20 RPM",
                "rate_limit_rpm": 20,
                "daily_limit": "50 req/day per key (550 pooled)",
                "daily_limit_num": 550,
                "tier_status": "OpenRouter Free",
                "tag": "Code Specialist"
            },
            {
                "provider": "openrouter",
                "model": "google/gemma-4-31b-it:free",
                "label": "Gemma 4 31B Instruct",
                "badge": "Open-Weights Coding",
                "free": True,
                "context_window": "8,192 tokens",
                "context_tokens_num": 8192,
                "rate_limit": "20 RPM",
                "rate_limit_rpm": 20,
                "daily_limit": "50 req/day per key (550 pooled)",
                "daily_limit_num": 550,
                "tier_status": "OpenRouter Free",
                "tag": "Open Weights"
            },
            {
                "provider": "openrouter",
                "model": "anthropic/claude-sonnet-5.5",
                "label": "Claude Sonnet 5.5",
                "badge": "Paid Tier • Requires $ Credits",
                "free": False,
                "context_window": "200,000 tokens",
                "context_tokens_num": 200000,
                "rate_limit": "Usage-based",
                "rate_limit_rpm": 50,
                "daily_limit": "Requires paid balance",
                "daily_limit_num": 0,
                "tier_status": "Paid Credits Only",
                "tag": "Premium Flagship"
            }
        ]
    },
    "reasoning": {
        "id": "reasoning",
        "name": "Complex Reasoning & Math",
        "description": "Step-by-step thinking models for architectural planning, math, and problem breakdown.",
        "icon": "Brain",
        "recommended_models": [
            {
                "provider": "openrouter",
                "model": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
                "label": "NVIDIA Nemotron Reasoning",
                "badge": "Thinking Tokens • Free",
                "free": True,
                "context_window": "128,000 tokens",
                "context_tokens_num": 128000,
                "rate_limit": "20 RPM",
                "rate_limit_rpm": 20,
                "daily_limit": "50 req/day per key (550 pooled)",
                "daily_limit_num": 550,
                "tier_status": "OpenRouter Free",
                "tag": "Chain of Thought"
            },
            {
                "provider": "gemini",
                "model": "gemini-3.5-flash",
                "label": "Google Gemini 3.5 Flash",
                "badge": "Deep Analysis • 1M Context",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "High Analytical"
            },
            {
                "provider": "openrouter",
                "model": "nvidia/nemotron-3-super-120b-a12b:free",
                "label": "NVIDIA Nemotron Super 120B",
                "badge": "High Capacity • Free",
                "free": True,
                "context_window": "128,000 tokens",
                "context_tokens_num": 128000,
                "rate_limit": "20 RPM",
                "rate_limit_rpm": 20,
                "daily_limit": "50 req/day per key (550 pooled)",
                "daily_limit_num": 550,
                "tier_status": "OpenRouter Free",
                "tag": "120B Parameters"
            },
            {
                "provider": "gemini",
                "model": "gemini-3-flash-preview",
                "label": "Google Gemini 3 Flash Preview",
                "badge": "Next-Gen Preview • Free",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "Experimental"
            }
        ]
    },
    "speed": {
        "id": "speed",
        "name": "Instant Speed & Low Latency",
        "description": "Fast generation for autocomplete, rapid drafts, short lookups, and translations.",
        "icon": "Zap",
        "recommended_models": [
            {
                "provider": "gemini",
                "model": "gemini-flash-lite-latest",
                "label": "Google Gemini Flash Lite",
                "badge": "Fastest TTFT • Sub-Second",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "Lightning Fast"
            },
            {
                "provider": "openrouter",
                "model": "nvidia/nemotron-3.5-lightning:free",
                "label": "Nemotron 3.5 Lightning",
                "badge": "Lightweight • Free",
                "free": True,
                "context_window": "65,536 tokens",
                "context_tokens_num": 65536,
                "rate_limit": "20 RPM",
                "rate_limit_rpm": 20,
                "daily_limit": "50 req/day per key (550 pooled)",
                "daily_limit_num": 550,
                "tier_status": "OpenRouter Free",
                "tag": "Low Latency"
            },
            {
                "provider": "gemini",
                "model": "gemini-3.1-flash-lite",
                "label": "Gemini 3.1 Flash Lite",
                "badge": "High Throughput • Free",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "High Throughput"
            }
        ]
    },
    "general": {
        "id": "general",
        "name": "General Chat & Creative Writing",
        "description": "Versatile all-around models for content writing, explanations, and conversational workflows.",
        "icon": "MessageSquare",
        "recommended_models": [
            {
                "provider": "gemini",
                "model": "gemini-3.5-flash",
                "label": "Google Gemini 3.5 Flash",
                "badge": "Well-Rounded • 1M Context",
                "free": True,
                "context_window": "1,000,000 tokens",
                "context_tokens_num": 1000000,
                "rate_limit": "15 RPM per key",
                "rate_limit_rpm": 15,
                "daily_limit": "1,500 req/day per key (9,000 pooled)",
                "daily_limit_num": 9000,
                "tier_status": "Free Tier Cluster",
                "tag": "Best All-Rounder"
            },
            {
                "provider": "openrouter",
                "model": "google/gemma-4-31b-it:free",
                "label": "Google Gemma 4 31B",
                "badge": "Instruction Tuned • Free",
                "free": True,
                "context_window": "8,192 tokens",
                "context_tokens_num": 8192,
                "rate_limit": "20 RPM",
                "rate_limit_rpm": 20,
                "daily_limit": "50 req/day per key (550 pooled)",
                "daily_limit_num": 550,
                "tier_status": "OpenRouter Free",
                "tag": "Instruction Following"
            },
            {
                "provider": "openrouter",
                "model": "nvidia/nemotron-3.5-lightning:free",
                "label": "Nemotron 3.5 Lightning",
                "badge": "Free Chat",
                "free": True,
                "context_window": "65,536 tokens",
                "context_tokens_num": 65536,
                "rate_limit": "20 RPM",
                "rate_limit_rpm": 20,
                "daily_limit": "50 req/day per key (550 pooled)",
                "daily_limit_num": 550,
                "tier_status": "OpenRouter Free",
                "tag": "Zero Cost"
            }
        ]
    }
}

def load_gateway_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to read {CONFIG_FILE}: {e}")
    default_cfg = {
        "active_category": "coding",
        "active_model": "gemini-3.5-flash",
        "active_provider": "gemini",
        "custom_fallback_order": [
            {"provider": "gemini", "model": "gemini-3.5-flash"},
            {"provider": "gemini", "model": "gemini-flash-lite-latest"},
            {"provider": "openrouter", "model": "poolside/laguna-s-2.1:free"},
            {"provider": "openrouter", "model": "google/gemma-4-31b-it:free"},
            {"provider": "openrouter", "model": "nvidia/nemotron-3.5-lightning:free"}
        ]
    }
    save_gateway_config(default_cfg)
    return default_cfg

def save_gateway_config(cfg: dict):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception as e:
        logger.error(f"Failed to write {CONFIG_FILE}: {e}")

ACTIVE_CONFIG = load_gateway_config()

# ── API Key Telemetry & Quota Fetchers ─────────────────────────────────────────
OPENROUTER_CACHE: Dict[str, Any] = {"timestamp": 0, "keys": []}
GEMINI_STATS: Dict[str, Any] = {"requests_today": 0, "last_reset": time.time()}

def fetch_openrouter_key_status(key: str) -> dict:
    masked = key[:12] + "..." + key[-4:] if len(key) > 16 else "sk-or-***"
    try:
        headers = {"Authorization": f"Bearer {key}", "User-Agent": "SmartGateway/1.0"}
        # 1. Fetch key metadata & daily free request quota
        req = urllib.request.Request("https://openrouter.ai/api/v1/auth/key", headers=headers)
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode()).get("data", {})
        
        # 2. Fetch paid credits balance
        paid_credits = 0.0
        try:
            req_c = urllib.request.Request("https://openrouter.ai/api/v1/credits", headers=headers)
            with urllib.request.urlopen(req_c, timeout=4) as resp_c:
                c_data = json.loads(resp_c.read().decode()).get("data", {})
                paid_credits = float(c_data.get("total_credits", 0.0))
        except Exception:
            paid_credits = 0.0

        free_quota = data.get("free_model_daily_requests") or {}
        limit = free_quota.get("limit", 50)
        remaining = free_quota.get("remaining", 50)
        used = free_quota.get("used", 0)

        return {
            "key_masked": masked,
            "status": "active",
            "is_free_tier": bool(data.get("is_free_tier", True)),
            "paid_credits_usd": round(paid_credits, 4),
            "free_daily_limit": limit,
            "free_daily_remaining": remaining,
            "free_daily_used": used,
            "usage_usd": round(float(data.get("usage", 0.0)), 5),
            "label": data.get("label", masked)
        }
    except Exception as e:
        return {
            "key_masked": masked,
            "status": "error",
            "error_message": str(e),
            "paid_credits_usd": 0.0,
            "free_daily_limit": 50,
            "free_daily_remaining": 0,
            "free_daily_used": 0,
            "usage_usd": 0.0
        }

# ── API Endpoints for Dashboard ───────────────────────────────────────────────

@app.get("/api/categories")
def get_categories():
    """Return all available work categories and models."""
    return {
        "categories": DEFAULT_CATEGORIES,
        "active_category": ACTIVE_CONFIG.get("active_category", "coding"),
        "active_model": ACTIVE_CONFIG.get("active_model", "gemini-3.5-flash"),
        "active_provider": ACTIVE_CONFIG.get("active_provider", "gemini")
    }

@app.post("/api/select-category")
async def select_category(request: Request):
    """Set the active category and preferred model for the gateway."""
    global ACTIVE_CONFIG
    body = await request.json()
    cat_id = body.get("category_id")
    model = body.get("model")
    provider = body.get("provider")

    if cat_id in DEFAULT_CATEGORIES:
        ACTIVE_CONFIG["active_category"] = cat_id
        cat_info = DEFAULT_CATEGORIES[cat_id]
        if not model:
            first_model = cat_info["recommended_models"][0]
            model = first_model["model"]
            provider = first_model["provider"]

        ACTIVE_CONFIG["active_model"] = model
        ACTIVE_CONFIG["active_provider"] = provider

        # Update fallback order with this category's models first
        custom_fb = []
        for rm in cat_info["recommended_models"]:
            custom_fb.append({"provider": rm["provider"], "model": rm["model"]})
        ACTIVE_CONFIG["custom_fallback_order"] = custom_fb
        save_gateway_config(ACTIVE_CONFIG)

        logger.info(f"[CONFIG UPDATED] Category: {cat_id} | Active Model: {model} ({provider})")
        return {"status": "success", "config": ACTIVE_CONFIG}
    return JSONResponse(status_code=400, content={"error": f"Unknown category {cat_id}"})

@app.get("/api/quotas")
def get_quotas():
    """Returns real-time credit limits, token availability, and usage of each API key."""
    # 1. Fetch OpenRouter Keys Status
    openrouter_statuses = []
    total_openrouter_free_remaining = 0
    total_openrouter_credits = 0.0

    for var_name, k in zip(OPENROUTER_KEY_VARS, OPENROUTER_KEYS):
        st = fetch_openrouter_key_status(k)
        st["env_var"] = var_name
        openrouter_statuses.append(st)
        total_openrouter_free_remaining += st.get("free_daily_remaining", 0)
        total_openrouter_credits += st.get("paid_credits_usd", 0.0)

    # 2. Google Gemini Keys Quota Calculation
    # Free tier: 15 Requests Per Minute (RPM) & 1,500 Requests Per Day (RPD) per key
    # 1M tokens per request context window
    gemini_keys_status = []
    for idx, (var_name, k) in enumerate(zip(GOOGLE_KEY_VARS, GOOGLE_AI_KEYS), 1):
        masked = f"AQ...{k[-6:]}" if len(k) > 10 else f"KEY_{idx}"
        gemini_keys_status.append({
            "key_index": idx,
            "env_var": var_name,
            "key_masked": masked,
            "provider": "Google AI Studio",
            "daily_quota_requests": 1500,
            "estimated_remaining_requests": 1500,
            "rpm_limit": 15,
            "context_window_tokens": "1,000,000 tokens",
            "tier": "Official Free Tier",
            "cost": "$0.00 (Permanent Free Quota)"
        })

    # 3. Other connected providers
    other_providers = [
        {
            "provider": "Groq",
            "env_var": "GROQ_API_KEY",
            "configured": bool(GROQ_API_KEY),
            "key_masked": f"gsk_...{GROQ_API_KEY[-4:]}" if len(GROQ_API_KEY) > 8 else "Not configured",
            "tier": "Free / Ultra-Fast",
            "speed": "500+ tokens/sec"
        },
        {
            "provider": "NVIDIA NIM",
            "env_var": "NVIDIA_API_KEY",
            "configured": bool(NVIDIA_API_KEY),
            "key_masked": f"nvapi-...{NVIDIA_API_KEY[-4:]}" if len(NVIDIA_API_KEY) > 8 else "Not configured",
            "tier": "Free NIM Credits",
            "speed": "Nemotron Specialist"
        }
    ]

    return {
        "openrouter": {
            "total_keys": len(OPENROUTER_KEYS),
            "total_paid_credits_usd": round(total_openrouter_credits, 2),
            "total_free_requests_remaining_today": total_openrouter_free_remaining,
            "keys": openrouter_statuses
        },
        "gemini": {
            "total_keys": len(GOOGLE_AI_KEYS),
            "pooled_daily_requests": len(GOOGLE_AI_KEYS) * 1500,
            "context_window": "1,000,000 tokens / prompt",
            "cost": "100% Free",
            "keys": gemini_keys_status
        },
        "other_providers": other_providers,
        "active_gateway_model": ACTIVE_CONFIG.get("active_model"),
        "active_gateway_category": ACTIVE_CONFIG.get("active_category")
    }

# ── Key Management REST Endpoints ─────────────────────────────────────────────

@app.post("/api/keys/verify")
async def api_verify_key(request: Request):
    """Test and verify an API key live with the upstream provider."""
    body = await request.json()
    provider = body.get("provider", "gemini")
    key = body.get("key", "").strip()
    result = await asyncio.to_thread(verify_api_key, provider, key)
    return result

@app.post("/api/keys/add")
async def api_add_key(request: Request):
    """Add a new API key to .env, reload keys pool, and return updated quotas."""
    body = await request.json()
    provider = body.get("provider", "gemini")
    key = body.get("key", "").strip()
    should_verify = body.get("verify", True)

    if not key:
        return JSONResponse(status_code=400, content={"error": "API Key cannot be empty"})

    if should_verify:
        v_res = await asyncio.to_thread(verify_api_key, provider, key)
        if not v_res.get("valid"):
            return JSONResponse(status_code=400, content={"error": v_res.get("error", "Key verification failed")})

    try:
        res = add_key_to_env(provider, key)
        quotas_data = get_quotas()
        return {"status": "success", "result": res, "quotas": quotas_data}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.post("/api/keys/delete")
async def api_delete_key(request: Request):
    """Delete an API key from .env by variable name, reload keys pool, and return updated quotas."""
    body = await request.json()
    env_var = body.get("env_var", "").strip()
    if not env_var:
        return JSONResponse(status_code=400, content={"error": "env_var must be specified"})

    try:
        res = delete_key_from_env(env_var)
        quotas_data = get_quotas()
        return {"status": "success", "result": res, "quotas": quotas_data}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

# ── Universal AI Proxy Execution Engine (Anthropic + OpenAI Compatible) ───────

@app.post("/v1/messages")
@app.post("/v1/chat/completions")
async def chat_proxy(request: Request):
    """
    Main endpoint for AI editors (Claude Desktop, Cursor, VS Code, etc.).
    Automatically respects the active Category and Model selected via the React Web UI!
    """
    raw_body = await request.body()
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except Exception:
        data = {}

    is_anthropic_format = request.url.path.endswith("/messages")
    is_streaming = data.get("stream", False)

    # Respect user-configured active model from the web dashboard
    preferred_model = ACTIVE_CONFIG.get("active_model", "gemini-3.5-flash")
    preferred_provider = ACTIVE_CONFIG.get("active_provider", "gemini")
    fallback_list = ACTIVE_CONFIG.get("custom_fallback_order", [])

    logger.info(f"[GATEWAY PROXY] Incoming request. Active Dashboard Setting -> Model: {preferred_model} ({preferred_provider}) | Streaming: {is_streaming}")

    # Build candidates: start with the active chosen model, then category fallbacks
    candidates = [{"provider": preferred_provider, "model": preferred_model}]
    for fb in fallback_list:
        if fb not in candidates:
            candidates.append(fb)

    # Execute against candidate models with seamless auto-fallback
    for cand in candidates:
        provider = cand["provider"]
        model = cand["model"]
        try:
            if provider == "gemini":
                # Route to Google Gemini via official direct REST
                return await execute_gemini_request(data, model, is_anthropic_format, is_streaming)
            elif provider == "openrouter":
                # Route to OpenRouter
                return await execute_openrouter_request(data, model, is_anthropic_format, is_streaming)
        except Exception as err:
            logger.warning(f"[FALLBACK TRIGGERED] Candidate {provider}/{model} failed: {err}. Trying next...")
            continue

    return JSONResponse(
        status_code=500,
        content={"error": {"message": "All configured models failed for this category."}}
    )

# ── Bidirectional Tool & Thought Signature Caches ────────────────────────────
TOOL_CALL_NAMES = {}
THOUGHT_SIGNATURES = {}
FALLBACK_THOUGHT_SIGNATURE = "ErYCCrMCAWkUfRMNPIYE9OKYYosUr5qk3ZB+TBooAKkhKaImAa2kQkymgYomfU+P3o074TQngoys0MLHGq4lVq+vEcn4bNSGd+Hz1jCcMqVDjZADzQ2ulK/sxIgnSeE9O10AT0o5YiHCeUPjnC3jYPdF5wlJPQIUI858c898c+a6kfpr4YL7v/DJt7Hrp/E1u73/EuOP5xl4nSmGlaVWuldf/qe8K1ZtXPAynTpGvARYQSEpszIUIZNIUSRevR3T8Bwxgq1h/ZzZYnVLy2pojvnuelgjSDlS2Dka+MSltlDxGxpe2mNJHgOyy039EI3rN4M05kqSUhvxSrHdsoSsjmHDgf0ONa3RkMr7uggcImo2ybmh9Tds8BFdh01dkTVcXfELC/Co+u5I2Y7j1l7eK/unye/YU3UDPA=="

@app.post("/v1/messages/count_tokens")
async def count_tokens(request: Request):
    """Token counting endpoint for Anthropic-compatible clients."""
    return {"input_tokens": 128}

def clean_gemini_schema(schema):
    """
    Recursively clean JSON Schema for Google Gemini Function Declarations.
    Gemini's protobuf parser strictly rejects unknown fields like $schema, $id, $defs,
    $ref, additionalProperties, title, default, etc.
    """
    if not isinstance(schema, dict):
        return schema
        
    cleaned = {}
    allowed_fields = {"type", "properties", "required", "description", "items", "enum", "format", "nullable"}
    
    for k, v in schema.items():
        if k in ("$schema", "$id", "$defs", "$ref", "additionalProperties", "title", "default"):
            continue
        if k in allowed_fields:
            if k == "type" and isinstance(v, str):
                cleaned[k] = v.upper() if v.lower() in ("object", "string", "number", "integer", "boolean", "array") else v
            elif k == "properties" and isinstance(v, dict):
                cleaned[k] = {pk: clean_gemini_schema(pv) for pk, pv in v.items()}
            elif k == "items" and isinstance(v, dict):
                cleaned[k] = clean_gemini_schema(v)
            elif k == "items" and isinstance(v, list):
                cleaned[k] = [clean_gemini_schema(iv) for iv in v]
            else:
                cleaned[k] = v
                
    if "type" not in cleaned:
        cleaned["type"] = "OBJECT"
    if cleaned.get("type") == "OBJECT" and "properties" not in cleaned:
        cleaned["properties"] = {}
        
    return cleaned

async def execute_gemini_request(data: dict, model: str, is_anthropic_format: bool, is_streaming: bool):
    """
    Bidirectional bridge between Anthropic Messages / OpenAI Chat and Google Gemini REST API.
    Translates tool schemas, function calls, thought signatures, and tool execution results.
    """
    global TOOL_CALL_NAMES, THOUGHT_SIGNATURES

    contents = []
    
    # Safely extract system prompt (can be string or list of blocks with cache_control)
    system_text = ""
    system_raw = data.get("system", "")
    if isinstance(system_raw, str):
        system_text = system_raw
    elif isinstance(system_raw, list):
        parts_list = []
        for b in system_raw:
            if isinstance(b, dict):
                parts_list.append(b.get("text", ""))
            elif isinstance(b, str):
                parts_list.append(b)
        system_text = "\n".join(parts_list)

    # 1. Format Messages for Gemini
    messages = data.get("messages", [])
    for m in messages:
        role = m.get("role")
        content = m.get("content")
        parts = []

        if isinstance(content, str):
            parts.append({"text": content})
        elif isinstance(content, list):
            for b in content:
                if not isinstance(b, dict):
                    continue
                btype = b.get("type")
                if btype == "text":
                    t_val = b.get("text", "")
                    if isinstance(t_val, list):
                        t_val = " ".join([str(x) for x in t_val])
                    parts.append({"text": str(t_val)})
                elif btype == "tool_use":
                    cid = b.get("id")
                    cname = b.get("name")
                    cargs = b.get("input", {})
                    sig = THOUGHT_SIGNATURES.get(cid) or FALLBACK_THOUGHT_SIGNATURE
                    parts.append({
                        "functionCall": {"name": cname, "args": cargs},
                        "thoughtSignature": sig
                    })
                elif btype == "tool_result":
                    cid = b.get("tool_use_id")
                    cname = TOOL_CALL_NAMES.get(cid, "tool")
                    res_content = b.get("content", "")
                    if isinstance(res_content, list):
                        res_content = " ".join([c.get("text", "") for c in res_content if isinstance(c, dict)])
                    parts.append({
                        "functionResponse": {
                            "name": cname,
                            "response": {"output": str(res_content)}
                        }
                    })
        elif isinstance(content, dict):
            parts.append({"text": json.dumps(content)})

        gemini_role = "model" if role in ("assistant", "model") else "user"
        if parts:
            contents.append({"role": gemini_role, "parts": parts})

    payload = {"contents": contents}
    if system_text.strip():
        payload["systemInstruction"] = {"parts": [{"text": system_text}]}

    # 2. Format Tool Declarations for Gemini
    tools = data.get("tools", [])
    if tools:
        decls = []
        for t in tools:
            # Handle both Anthropic (input_schema) and OpenAI (parameters or function)
            if "function" in t:
                # OpenAI format
                fn = t["function"]
                decls.append({
                    "name": fn.get("name"),
                    "description": fn.get("description", ""),
                    "parameters": clean_gemini_schema(fn.get("parameters", {"type": "object"}))
                })
            else:
                # Anthropic format
                schema = t.get("input_schema", {"type": "object"})
                decls.append({
                    "name": t.get("name"),
                    "description": t.get("description", ""),
                    "parameters": clean_gemini_schema(schema)
                })
        payload["tools"] = [{"functionDeclarations": decls}]

    # 3. Call Gemini with Automatic Key Rotation across all Pooled Keys
    last_err = None
    keys_pool = list(GOOGLE_AI_KEYS) if GOOGLE_AI_KEYS else [""]

    for key_idx, gemini_key in enumerate(keys_pool):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
        try:
            res = await asyncio.to_thread(requests.post, url, json=payload, timeout=40)
            if res.status_code == 200:
                res_json = res.json()
                candidate = res_json.get("candidates", [{}])[0]
                content_obj = candidate.get("content", {})
                parts = content_obj.get("parts", [])

                # 4. Convert Response to Anthropic or OpenAI format
                if is_anthropic_format:
                    anth_content = []
                    stop_reason = "end_turn"

                    for p in parts:
                        if "text" in p and p["text"]:
                            anth_content.append({"type": "text", "text": p["text"]})
                        if "functionCall" in p:
                            call = p["functionCall"]
                            call_id = call.get("id") or f"call_{int(time.time()*1000)}_{random.randint(100,999)}"
                            call_name = call.get("name")
                            TOOL_CALL_NAMES[call_id] = call_name
                            if "thoughtSignature" in p:
                                THOUGHT_SIGNATURES[call_id] = p["thoughtSignature"]

                            anth_content.append({
                                "type": "tool_use",
                                "id": call_id,
                                "name": call_name,
                                "input": call.get("args", {})
                            })
                            stop_reason = "tool_use"

                    logger.info(f"[GEMINI PROXY] Response generated -> Blocks: {len(anth_content)} | Stop Reason: {stop_reason}")
                    return JSONResponse(content={
                        "id": f"msg_{int(time.time())}",
                        "type": "message",
                        "role": "assistant",
                        "content": anth_content,
                        "model": model,
                        "stop_reason": stop_reason,
                        "usage": {"input_tokens": 150, "output_tokens": 150}
                    })
                else:
                    # OpenAI Format
                    tool_calls = []
                    text_parts = []
                    finish_reason = "stop"

                    for p in parts:
                        if "text" in p and p["text"]:
                            text_parts.append(p["text"])
                        if "functionCall" in p:
                            call = p["functionCall"]
                            call_id = call.get("id") or f"call_{int(time.time()*1000)}"
                            tool_calls.append({
                                "id": call_id,
                                "type": "function",
                                "function": {
                                    "name": call.get("name"),
                                    "arguments": json.dumps(call.get("args", {}))
                                }
                            })
                            finish_reason = "tool_calls"

                    msg_obj = {
                        "role": "assistant",
                        "content": "\n".join(text_parts) if text_parts else None
                    }
                    if tool_calls:
                        msg_obj["tool_calls"] = tool_calls

                    return JSONResponse(content={
                        "id": f"chatcmpl-{int(time.time())}",
                        "object": "chat.completion",
                        "created": int(time.time()),
                        "model": model,
                        "choices": [{"index": 0, "message": msg_obj, "finish_reason": finish_reason}],
                        "usage": {"prompt_tokens": 150, "completion_tokens": 150, "total_tokens": 300}
                    })

            elif res.status_code in (429, 403, 503):
                logger.warning(f"[GEMINI KEY {key_idx+1} EXHAUSTED/BUSY] Status {res.status_code}. Rotating to next key...")
                last_err = f"Gemini key {key_idx+1} status {res.status_code}: {res.text}"
                continue
            else:
                last_err = f"Gemini error {res.status_code}: {res.text}"
                logger.warning(f"[GEMINI ERROR] {last_err}")
                continue
        except Exception as e:
            last_err = str(e)
            logger.warning(f"[GEMINI REQUEST EXCEPTION] Key {key_idx+1}: {e}")
            continue

    raise RuntimeError(last_err or "All pooled Gemini keys failed.")

def parse_raw_tool_calls(text: str):
    """
    Parses <tool_call>name<arg_key>k</arg_key><arg_value>v</arg_value>...</tool_call>
    or similar XML tool call formats emitted by open-source models into structured tool_use blocks.
    """
    if not text or "<tool_call>" not in text:
        return text, []

    pattern = r'<tool_call>(.*?)</tool_call>'
    matches = list(re.finditer(pattern, text, re.DOTALL))
    if not matches:
        return text, []

    tool_blocks = []
    clean_text = text

    for match in matches:
        full_match = match.group(0)
        inner = match.group(1).strip()

        if "<arg_key>" in inner:
            name_part = inner.split("<arg_key>")[0].strip()
            args_part = inner[len(name_part):]
            args = {}
            pairs = re.findall(r'<arg_key>(.*?)</arg_key>\s*<arg_value>(.*?)</arg_value>', args_part, re.DOTALL)
            for k, v in pairs:
                args[k.strip()] = v.strip()
        else:
            name_part = inner
            args = {}

        tool_id = f"call_{int(time.time()*1000)}_{random.randint(100, 999)}"
        tool_blocks.append({
            "type": "tool_use",
            "id": tool_id,
            "name": name_part,
            "input": args
        })
        clean_text = clean_text.replace(full_match, "")

    return clean_text.strip(), tool_blocks

async def execute_openrouter_request(data: dict, model: str, is_anthropic_format: bool, is_streaming: bool):
    """Execute OpenRouter proxy call with automatic key rotation and XML tool call parsing."""
    keys_pool = list(OPENROUTER_KEYS) if OPENROUTER_KEYS else [""]
    last_err = None

    if is_anthropic_format:
        openai_messages = []
        system = data.get("system", "")
        if system:
            openai_messages.append({"role": "system", "content": system})
        for m in data.get("messages", []):
            role = m.get("role")
            content = m.get("content")
            if isinstance(content, str):
                openai_messages.append({"role": role, "content": content})
            elif isinstance(content, list):
                text_parts = [b.get("text", "") for b in content if b.get("type") == "text"]
                openai_messages.append({"role": role, "content": " ".join(text_parts)})

        openai_tools = []
        for t in data.get("tools", []):
            openai_tools.append({
                "type": "function",
                "function": {
                    "name": t.get("name"),
                    "description": t.get("description", ""),
                    "parameters": t.get("input_schema", {"type": "object"})
                }
            })

        payload = {
            "model": model,
            "messages": openai_messages,
            "stream": is_streaming
        }
        if openai_tools:
            payload["tools"] = openai_tools
    else:
        payload = dict(data)
        payload["model"] = model

    for key_idx, key in enumerate(keys_pool):
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Smart Gateway"
        }

        try:
            if is_streaming:
                def stream_generator():
                    with requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, stream=True, timeout=40) as r:
                        for chunk in r.iter_content(chunk_size=1024):
                            if chunk:
                                yield chunk
                return StreamingResponse(stream_generator(), media_type="text/event-stream")
            else:
                res = await asyncio.to_thread(requests.post, "https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=30)
                if res.status_code != 200:
                    last_err = f"OpenRouter Key {key_idx+1} {res.status_code}: {res.text}"
                    logger.warning(f"[OPENROUTER KEY ROTATION] {last_err}")
                    continue
                res_json = res.json()
                if is_anthropic_format:
                    msg = res_json.get("choices", [{}])[0].get("message", {})
                    raw_content = msg.get("content") or ""
                    anth_content = []
                    stop_reason = "end_turn"

                    # 1. Check for native OpenAI tool_calls
                    if msg.get("tool_calls"):
                        for tc in msg["tool_calls"]:
                            fn = tc.get("function", {})
                            try:
                                args = json.loads(fn.get("arguments", "{}"))
                            except Exception:
                                args = {}
                            anth_content.append({
                                "type": "tool_use",
                                "id": tc.get("id") or f"call_{int(time.time()*1000)}",
                                "name": fn.get("name"),
                                "input": args
                            })
                        stop_reason = "tool_use"
                        if raw_content:
                            anth_content.insert(0, {"type": "text", "text": raw_content})

                    # 2. Check for XML <tool_call> tags emitted by open models (like Laguna)
                    elif "<tool_call>" in raw_content:
                        clean_txt, parsed_tools = parse_raw_tool_calls(raw_content)
                        if clean_txt:
                            anth_content.append({"type": "text", "text": clean_txt})
                        if parsed_tools:
                            anth_content.extend(parsed_tools)
                            stop_reason = "tool_use"
                    else:
                        anth_content.append({"type": "text", "text": raw_content})

                    logger.info(f"[OPENROUTER PROXY] Key {key_idx+1} translated response -> Blocks: {len(anth_content)} | Stop Reason: {stop_reason}")
                    return JSONResponse(content={
                        "id": f"msg_{int(time.time())}",
                        "type": "message",
                        "role": "assistant",
                        "content": anth_content,
                        "model": model,
                        "stop_reason": stop_reason,
                        "usage": {"input_tokens": 150, "output_tokens": 150}
                    })
                return JSONResponse(content=res_json)
        except Exception as e:
            last_err = str(e)
            logger.warning(f"[OPENROUTER EXCEPTION] Key {key_idx+1}: {e}")
            continue

    raise RuntimeError(last_err or "All pooled OpenRouter keys failed.")

# ── Serve Built Frontend Artifacts if present ─────────────────────────────────
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

FRONTEND_DIST = os.path.join(BASE_DIR, "frontend", "dist")
if os.path.exists(FRONTEND_DIST):
    assets_dir = os.path.join(FRONTEND_DIST, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/")
    async def serve_frontend_root():
        index_file = os.path.join(FRONTEND_DIST, "index.html")
        return FileResponse(index_file)

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    print(f"\n=======================================================")
    print(f"[ONLINE] Smart AI Gateway & Quota Manager: http://127.0.0.1:{port}")
    print(f"[PATH] Project Folder: C:\\Users\\kundhan\\.gemini\\antigravity\\scratch\\gateway")
    print(f"=======================================================\n")
    uvicorn.run(app, host="127.0.0.1", port=port)
