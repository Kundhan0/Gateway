import React, { useState, useEffect } from 'react';
import { 
  Code2, 
  Brain, 
  Zap, 
  MessageSquare, 
  Key, 
  Cpu, 
  Activity, 
  CheckCircle2, 
  RefreshCw, 
  ShieldCheck, 
  AlertCircle,
  Sparkles,
  Server,
  Layers,
  ChevronRight,
  Gauge,
  Percent,
  Check,
  ExternalLink,
  Flame,
  Clock,
  ArrowRight,
  Plus,
  Trash2,
  X,
  Eye,
  EyeOff,
  AlertTriangle,
  Lock
} from 'lucide-react';

const API_BASE = "http://127.0.0.1:8000";

const iconMap = {
  Code2: Code2,
  Brain: Brain,
  Zap: Zap,
  MessageSquare: MessageSquare
};

export default function App() {
  const [categories, setCategories] = useState({});
  const [activeCategory, setActiveCategory] = useState("coding");
  const [activeModel, setActiveModel] = useState("");
  const [activeProvider, setActiveProvider] = useState("");
  const [quotas, setQuotas] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [activeTab, setActiveTab] = useState("categories"); // 'categories' | 'models' | 'quotas'
  const [modelFilter, setModelFilter] = useState("all"); // 'all' | 'gemini' | 'openrouter'

  // Key Management State
  const [showAddModal, setShowAddModal] = useState(false);
  const [newKeyProvider, setNewKeyProvider] = useState("gemini");
  const [newKeyValue, setNewKeyValue] = useState("");
  const [showKeySecret, setShowKeySecret] = useState(false);
  const [verifyBeforeAdd, setVerifyBeforeAdd] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState(null);
  const [addingKey, setAddingKey] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deletingKey, setDeletingKey] = useState(false);
  const [toast, setToast] = useState(null);

  const showToast = (message, type = "success") => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 4000);
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchQuotasOnly, 15000);
    return () => clearInterval(interval);
  }, []);

  const handleVerifyKey = async () => {
    if (!newKeyValue.trim()) {
      setVerifyResult({ valid: false, error: "Please paste or enter an API key first." });
      return;
    }
    try {
      setVerifying(true);
      setVerifyResult(null);
      const res = await fetch(`${API_BASE}/api/keys/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider: newKeyProvider, key: newKeyValue.trim() })
      });
      const data = await res.json();
      setVerifyResult(data);
    } catch (err) {
      setVerifyResult({ valid: false, error: err.message || "Failed to reach verification endpoint" });
    } finally {
      setVerifying(false);
    }
  };

  const handleAddKey = async (e) => {
    e?.preventDefault();
    if (!newKeyValue.trim()) {
      setVerifyResult({ valid: false, error: "API Key cannot be blank." });
      return;
    }
    try {
      setAddingKey(true);
      const res = await fetch(`${API_BASE}/api/keys/add`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          provider: newKeyProvider,
          key: newKeyValue.trim(),
          verify: verifyBeforeAdd
        })
      });
      const data = await res.json();
      if (!res.ok || data.error) {
        setVerifyResult({ valid: false, error: data.error || "Failed to add key." });
        return;
      }
      if (data.quotas) {
        setQuotas(data.quotas);
      } else {
        fetchQuotasOnly();
      }
      setShowAddModal(false);
      setNewKeyValue("");
      setVerifyResult(null);
      showToast(`Key successfully added to pool (${data.result?.env_var})!`, "success");
    } catch (err) {
      setVerifyResult({ valid: false, error: err.message || "Failed to connect to gateway." });
    } finally {
      setAddingKey(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget?.env_var) return;
    try {
      setDeletingKey(true);
      const res = await fetch(`${API_BASE}/api/keys/delete`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ env_var: deleteTarget.env_var })
      });
      const data = await res.json();
      if (!res.ok || data.error) {
        showToast(data.error || "Failed to delete key.", "error");
        return;
      }
      if (data.quotas) {
        setQuotas(data.quotas);
      } else {
        fetchQuotasOnly();
      }
      showToast(`Key ${deleteTarget.key_masked} (${deleteTarget.env_var}) deleted.`, "success");
      setDeleteTarget(null);
    } catch (err) {
      showToast(err.message || "Key deletion failed.", "error");
    } finally {
      setDeletingKey(false);
    }
  };

  const fetchData = async () => {
    try {
      setLoading(true);
      const [catRes, quotaRes] = await Promise.all([
        fetch(`${API_BASE}/api/categories`),
        fetch(`${API_BASE}/api/quotas`)
      ]);
      const catData = await catRes.json();
      const quotaData = await quotaRes.json();

      setCategories(catData.categories || {});
      setActiveCategory(catData.active_category || "coding");
      setActiveModel(catData.active_model || "");
      setActiveProvider(catData.active_provider || "");
      setQuotas(quotaData);
    } catch (err) {
      console.error("Failed to connect to gateway:", err);
    } finally {
      setLoading(false);
    }
  };

  const fetchQuotasOnly = async () => {
    try {
      const quotaRes = await fetch(`${API_BASE}/api/quotas`);
      const quotaData = await quotaRes.json();
      setQuotas(quotaData);
    } catch (err) {
      console.error("Quota refresh error:", err);
    }
  };

  const handleSelectCategory = async (catId, modelObj = null) => {
    try {
      setUpdating(true);
      const targetModel = modelObj ? modelObj.model : categories[catId]?.recommended_models[0]?.model;
      const targetProvider = modelObj ? modelObj.provider : categories[catId]?.recommended_models[0]?.provider;

      const res = await fetch(`${API_BASE}/api/select-category`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          category_id: catId,
          model: targetModel,
          provider: targetProvider
        })
      });

      if (res.ok) {
        setActiveCategory(catId);
        setActiveModel(targetModel);
        setActiveProvider(targetProvider);
        fetchQuotasOnly();
      }
    } catch (err) {
      console.error("Failed to update active category:", err);
    } finally {
      setUpdating(false);
    }
  };

  const handleSelectDirectModel = async (modelObj) => {
    try {
      setUpdating(true);
      // find which category contains this model, or keep current
      let foundCat = activeCategory;
      for (const [cid, cdata] of Object.entries(categories)) {
        if (cdata.recommended_models?.some(m => m.model === modelObj.model)) {
          foundCat = cid;
          break;
        }
      }

      const res = await fetch(`${API_BASE}/api/select-category`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          category_id: foundCat,
          model: modelObj.model,
          provider: modelObj.provider
        })
      });

      if (res.ok) {
        setActiveCategory(foundCat);
        setActiveModel(modelObj.model);
        setActiveProvider(modelObj.provider);
        fetchQuotasOnly();
      }
    } catch (err) {
      console.error("Failed to switch model:", err);
    } finally {
      setUpdating(false);
    }
  };

  // Antigravity-style limit and percentage calculation
  const getModelLimitStats = (model) => {
    if (model.provider === 'gemini') {
      const totalKeys = quotas?.gemini?.total_keys || 6;
      const pooledDaily = totalKeys * 1500;
      return {
        percentage: 100,
        remainingText: `${pooledDaily.toLocaleString()} / ${pooledDaily.toLocaleString()} reqs left`,
        status: "Optimal Capacity",
        statusColor: "emerald",
        resetText: "Resets daily at 00:00 UTC",
        contextPct: 100,
        contextText: model.context_window || "1,000,000 tokens",
        rpmText: `${model.rate_limit_rpm || 15} RPM / key (${(model.rate_limit_rpm || 15) * totalKeys} RPM pool)`,
        dailyPoolText: `${pooledDaily.toLocaleString()} reqs / day (${totalKeys} pooled keys)`,
        isFree: true,
        costText: "$0.00 Permanent Free Tier"
      };
    } else if (model.free) {
      const totalKeys = quotas?.openrouter?.total_keys || 11;
      const totalLimit = totalKeys * 50;
      const remaining = quotas?.openrouter?.total_free_requests_remaining_today ?? totalLimit;
      const pct = totalLimit > 0 ? Math.min(100, Math.max(0, Math.round((remaining / totalLimit) * 100))) : 95;
      
      let statusColor = "emerald";
      let status = "Available";
      if (pct < 20) {
        statusColor = "rose";
        status = "Low Quota";
      } else if (pct < 60) {
        statusColor = "amber";
        status = "Moderate";
      }

      const tokensNum = model.context_tokens_num || 65536;
      const ctxPct = Math.min(100, Math.round((tokensNum / 1000000) * 100));

      return {
        percentage: pct,
        remainingText: `${remaining} / ${totalLimit} reqs remaining today`,
        status,
        statusColor,
        resetText: "Resets daily at 00:00 UTC",
        contextPct: ctxPct > 5 ? ctxPct : 10,
        contextText: model.context_window || "65,536 tokens",
        rpmText: `${model.rate_limit_rpm || 20} RPM per key`,
        dailyPoolText: `${totalLimit} reqs / day (${totalKeys} keys pool)`,
        isFree: true,
        costText: "$0.00 Free Tier Model"
      };
    } else {
      // Paid model
      const credits = quotas?.openrouter?.total_paid_credits_usd || 0.0;
      const pct = credits > 0 ? Math.min(100, Math.round((credits / 10.0) * 100)) : 0;
      return {
        percentage: pct,
        remainingText: `$${credits.toFixed(2)} USD paid balance remaining`,
        status: credits > 0 ? "Active Balance" : "Deposit Required",
        statusColor: credits > 0 ? "emerald" : "rose",
        resetText: "Prepaid usage (no daily reset)",
        contextPct: 20,
        contextText: model.context_window || "200,000 tokens",
        rpmText: "Tier-based (Pay-per-token)",
        dailyPoolText: credits > 0 ? "Active Paid Stream" : "Unavailable (Balance $0.00)",
        isFree: false,
        costText: "Paid ($ Credits Required)"
      };
    }
  };

  // Collect all unique models across all categories for the Model Limits tab
  const allDistinctModels = React.useMemo(() => {
    const map = new Map();
    Object.values(categories).forEach(cat => {
      cat.recommended_models?.forEach(m => {
        if (!map.has(m.model)) {
          map.set(m.model, { ...m, categories: [cat.name] });
        } else {
          const existing = map.get(m.model);
          if (!existing.categories.includes(cat.name)) {
            existing.categories.push(cat.name);
          }
        }
      });
    });
    return Array.from(map.values());
  }, [categories]);

  const filteredModels = React.useMemo(() => {
    if (modelFilter === "gemini") {
      return allDistinctModels.filter(m => m.provider === "gemini");
    } else if (modelFilter === "openrouter") {
      return allDistinctModels.filter(m => m.provider === "openrouter");
    }
    return allDistinctModels;
  }, [allDistinctModels, modelFilter]);

  const currentCat = categories[activeCategory] || null;

  return (
    <div className="gateway-container">
      {/* Top Header */}
      <header className="header">
        <div className="header-brand">
          <div className="brand-logo">
            <Cpu className="icon-pulse" size={24} color="#3b82f6" />
          </div>
          <div>
            <h1 className="header-title">Smart AI Gateway & Quota Manager</h1>
            <p className="header-subtitle">Category-Based Routing • Antigravity Model Limit Percentages • Live Key Balances</p>
          </div>
        </div>

        <div className="header-actions">
          <div className="status-pill">
            <span className="live-dot"></span>
            <span>Gateway Active :8000</span>
          </div>
          <button 
            className="btn-add-key-header" 
            onClick={() => {
              setShowAddModal(true);
              setVerifyResult(null);
            }}
            title="Add a new API key (Gemini, OpenRouter, Groq, NVIDIA)"
          >
            <Plus size={16} />
            <span>Add API Key</span>
          </button>
          <button className="btn-refresh" onClick={fetchData} disabled={loading || updating}>
            <RefreshCw size={16} className={updating ? "icon-spin" : ""} />
            <span>Refresh</span>
          </button>
        </div>
      </header>

      {/* Main Navigation Tabs */}
      <div className="nav-tabs">
        <button 
          className={`tab-btn ${activeTab === 'categories' ? 'active' : ''}`}
          onClick={() => setActiveTab('categories')}
        >
          <Layers size={18} />
          <span>Work Categories & Router</span>
        </button>

        <button 
          className={`tab-btn ${activeTab === 'models' ? 'active' : ''}`}
          onClick={() => setActiveTab('models')}
        >
          <Gauge size={18} />
          <span>Model Limits & Percentages</span>
          <span className="badge-count badge-blue">
            {allDistinctModels.length} Models
          </span>
        </button>

        <button 
          className={`tab-btn ${activeTab === 'quotas' ? 'active' : ''}`}
          onClick={() => setActiveTab('quotas')}
        >
          <Key size={18} />
          <span>API Key Quotas & Tokens</span>
          {quotas && (
            <span className="badge-count">
              {(quotas.openrouter?.total_keys || 0) + (quotas.gemini?.total_keys || 0)} Keys
            </span>
          )}
        </button>
      </div>

      {loading ? (
        <div className="loading-state">
          <RefreshCw size={36} className="icon-spin text-blue" />
          <p>Connecting to Gateway Telemetry...</p>
        </div>
      ) : activeTab === 'categories' ? (
        <div className="categories-layout">
          {/* Left Column: Categories List */}
          <div className="cat-sidebar">
            <h2 className="section-heading">Select Task Category</h2>
            <div className="cat-grid">
              {Object.values(categories).map((cat) => {
                const IconComponent = iconMap[cat.icon] || Code2;
                const isSelected = activeCategory === cat.id;

                return (
                  <div 
                    key={cat.id} 
                    className={`cat-card ${isSelected ? 'selected' : ''}`}
                    onClick={() => handleSelectCategory(cat.id)}
                  >
                    <div className="cat-card-header">
                      <div className={`cat-icon-box ${isSelected ? 'selected' : ''}`}>
                        <IconComponent size={22} />
                      </div>
                      {isSelected && (
                        <div className="active-badge">
                          <CheckCircle2 size={14} />
                          <span>Active Router</span>
                        </div>
                      )}
                    </div>
                    <h3 className="cat-name">{cat.name}</h3>
                    <p className="cat-desc">{cat.description}</p>
                    <div className="cat-footer">
                      <span className="cat-model-count">{cat.recommended_models.length} Recommended Models</span>
                      <ChevronRight size={16} color={isSelected ? "#3b82f6" : "#64748b"} />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right Column: Recommended Models & Live Routing */}
          <div className="models-panel">
            <div className="panel-header">
              <div>
                <h2 className="section-heading">
                  Suitable Models for: <span className="text-blue">{currentCat?.name}</span>
                </h2>
                <p className="panel-subtitle">
                  Visual Antigravity-style limit percentages, remaining requests, and context windows.
                </p>
              </div>
              <div className="active-engine-badge">
                <span className="label">Current Route:</span>
                <span className="model-name">{activeModel}</span>
              </div>
            </div>

            <div className="models-list">
              {currentCat?.recommended_models.map((m, idx) => {
                const isCurrentModel = activeModel === m.model;
                const stats = getModelLimitStats(m);

                return (
                  <div 
                    key={m.model} 
                    className={`model-card ${isCurrentModel ? 'active-model' : ''}`}
                    onClick={() => handleSelectCategory(currentCat.id, m)}
                  >
                    <div className="model-card-top">
                      <div className="model-left">
                        <div className="model-index">{idx + 1}</div>
                        <div>
                          <div className="model-title-row">
                            <h4 className="model-name-text">{m.label}</h4>
                            {m.free ? (
                              <span className="badge-free">100% Free / Quota</span>
                            ) : (
                              <span className="badge-paid">Paid ($ Credits)</span>
                            )}
                            {m.tag && <span className="badge-tag">{m.tag}</span>}
                          </div>
                          <p className="model-id-code">
                            Provider: <strong>{m.provider.toUpperCase()}</strong> • Slug: <code>{m.model}</code>
                          </p>
                        </div>
                      </div>

                      <div className="model-right">
                        {isCurrentModel ? (
                          <span className="btn-active-status">
                            <CheckCircle2 size={16} />
                            Selected Route
                          </span>
                        ) : (
                          <button className="btn-select-model">
                            Set as Primary
                          </button>
                        )}
                      </div>
                    </div>

                    {/* Antigravity-Style Model Limit & Percentage Bar */}
                    <div className="model-quota-meter">
                      <div className="quota-meter-header">
                        <div className="meter-label-group">
                          <Gauge size={14} className="text-blue" />
                          <span className="meter-title">Model Limit Quota:</span>
                          <span className={`antigravity-pct-badge pct-${stats.statusColor}`}>
                            {stats.percentage}% Available
                          </span>
                          <span className={`status-pill-mini status-${stats.statusColor}`}>
                            {stats.status}
                          </span>
                        </div>
                        <span className="quota-remaining-label">
                          {stats.remainingText}
                        </span>
                      </div>

                      {/* Antigravity Glow Progress Bar */}
                      <div className="antigravity-bar-track">
                        <div 
                          className={`antigravity-bar-fill fill-${stats.statusColor}`}
                          style={{ width: `${stats.percentage}%` }}
                        />
                      </div>

                      {/* Metrics details strip */}
                      <div className="model-specs-grid">
                        <div className="spec-item">
                          <span className="spec-key">Context Window:</span>
                          <span className="spec-val highlight-val">{m.context_window}</span>
                        </div>
                        <div className="spec-item">
                          <span className="spec-key">Rate Limit:</span>
                          <span className="spec-val">{m.rate_limit}</span>
                        </div>
                        <div className="spec-item">
                          <span className="spec-key">Daily Quota:</span>
                          <span className="spec-val">{m.daily_limit}</span>
                        </div>
                        <div className="spec-item">
                          <span className="spec-key">Reset Cycle:</span>
                          <span className="spec-val text-muted">{stats.resetText}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Quick How-It-Works Box */}
            <div className="info-box">
              <Sparkles size={20} className="text-blue" />
              <div>
                <h4>Zero-Latency Auto-Fallback Guarantee</h4>
                <p>
                  When your AI editor sends prompts to <code>http://127.0.0.1:8000/v1/chat/completions</code> or <code>/v1/messages</code>, the gateway sends requests directly to your selected model above. If it hits a rate-limit, it instantly cascades to the next best model in the list.
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : activeTab === 'models' ? (
        /* Dedicated Model Limits & Percentages Tab */
        <div className="models-tab-layout">
          {/* Top Capacity Dashboard */}
          <div className="model-limits-banner">
            <div className="banner-left">
              <div className="banner-icon-box">
                <Gauge size={28} className="text-blue" />
              </div>
              <div>
                <h2 className="banner-title">Antigravity Model Quota Telemetry</h2>
                <p className="banner-subtitle">
                  Unified limit matrix across Google Gemini (6 keys) and OpenRouter (11 keys). All models reset daily at 00:00 UTC.
                </p>
              </div>
            </div>

            <div className="banner-pills">
              <div className="banner-pill">
                <span className="pill-num text-emerald">9,550</span>
                <span className="pill-lbl">Total Req / Day Pool</span>
              </div>
              <div className="banner-pill">
                <span className="pill-num text-blue">1,000,000</span>
                <span className="pill-lbl">Max Context Tokens</span>
              </div>
              <div className="banner-pill">
                <span className="pill-num text-amber">17</span>
                <span className="pill-lbl">API Keys Balanced</span>
              </div>
            </div>
          </div>

          {/* Filter Bar */}
          <div className="model-filters-row">
            <div className="filter-buttons">
              <button 
                className={`filter-btn ${modelFilter === 'all' ? 'active' : ''}`}
                onClick={() => setModelFilter('all')}
              >
                All Models ({allDistinctModels.length})
              </button>
              <button 
                className={`filter-btn ${modelFilter === 'gemini' ? 'active' : ''}`}
                onClick={() => setModelFilter('gemini')}
              >
                Google Gemini ({allDistinctModels.filter(m => m.provider === 'gemini').length})
              </button>
              <button 
                className={`filter-btn ${modelFilter === 'openrouter' ? 'active' : ''}`}
                onClick={() => setModelFilter('openrouter')}
              >
                OpenRouter ({allDistinctModels.filter(m => m.provider === 'openrouter').length})
              </button>
            </div>

            <div className="active-route-indicator">
              <span>Active Gateway Route:</span>
              <strong className="text-blue">{activeModel}</strong>
            </div>
          </div>

          {/* Models Grid with Antigravity Limit Cards */}
          <div className="models-limit-grid">
            {filteredModels.map((m) => {
              const stats = getModelLimitStats(m);
              const isSelected = activeModel === m.model;

              return (
                <div key={m.model} className={`limit-card ${isSelected ? 'limit-card-active' : ''}`}>
                  <div className="limit-card-header">
                    <div>
                      <div className="limit-card-title-row">
                        <h3 className="limit-card-title">{m.label}</h3>
                        {isSelected && (
                          <span className="active-tag">
                            <CheckCircle2 size={12} /> Active
                          </span>
                        )}
                      </div>
                      <div className="limit-card-meta">
                        <span className="meta-provider">{m.provider.toUpperCase()}</span>
                        <span className="meta-slug">{m.model}</span>
                      </div>
                    </div>

                    <div className="limit-card-badge-box">
                      <div className={`gauge-circle gauge-${stats.statusColor}`}>
                        <span className="gauge-num">{stats.percentage}%</span>
                      </div>
                    </div>
                  </div>

                  {/* Main Antigravity Quota Progress Bar */}
                  <div className="limit-progress-section">
                    <div className="progress-labels">
                      <span className="label-quota">Daily Limit Remaining</span>
                      <span className="label-rem">{stats.remainingText}</span>
                    </div>
                    <div className="antigravity-bar-track">
                      <div 
                        className={`antigravity-bar-fill fill-${stats.statusColor}`}
                        style={{ width: `${stats.percentage}%` }}
                      />
                    </div>
                  </div>

                  {/* Context Window Capacity Bar */}
                  <div className="context-capacity-section">
                    <div className="context-labels">
                      <span className="label-ctx">Context Window Capacity</span>
                      <span className="val-ctx">{m.context_window}</span>
                    </div>
                    <div className="ctx-bar-track">
                      <div 
                        className="ctx-bar-fill"
                        style={{ width: `${stats.contextPct}%` }}
                      />
                    </div>
                  </div>

                  {/* Metrics details */}
                  <div className="limit-card-details">
                    <div className="detail-row">
                      <span className="detail-lbl">Rate Limit (RPM):</span>
                      <span className="detail-val">{m.rate_limit}</span>
                    </div>
                    <div className="detail-row">
                      <span className="detail-lbl">Daily Quota:</span>
                      <span className="detail-val">{m.daily_limit}</span>
                    </div>
                    <div className="detail-row">
                      <span className="detail-lbl">Cost / Key Tier:</span>
                      <span className="detail-val text-green">{stats.costText}</span>
                    </div>
                    <div className="detail-row">
                      <span className="detail-lbl">Categories:</span>
                      <div className="cat-tags">
                        {m.categories?.map(c => (
                          <span key={c} className="cat-tag-pill">{c}</span>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Bottom Action */}
                  <div className="limit-card-footer">
                    {isSelected ? (
                      <div className="btn-current-active">
                        <Check size={14} /> Currently Routing Traffic
                      </div>
                    ) : (
                      <button 
                        className="btn-set-active"
                        onClick={() => handleSelectDirectModel(m)}
                        disabled={updating}
                      >
                        Set as Active Gateway Route
                        <ArrowRight size={14} />
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        /* Quotas & Token Balance Tab */
        <div className="quotas-layout">
          {/* Header Action Banner */}
          <div className="quotas-header-card">
            <div className="quotas-header-text">
              <div className="quotas-title-group">
                <h2 className="quotas-main-title">API Key Pool & Resource Telemetry</h2>
                <span className="live-status-chip">
                  <span className="live-dot"></span>
                  Dynamic Pool Sync
                </span>
              </div>
              <p className="quotas-sub-desc">
                Add, delete, verify, and pool API keys across Google AI Studio, OpenRouter, Groq, and NVIDIA NIM.
                Changes immediately re-pool without requiring a backend server restart.
              </p>
            </div>
            <button 
              className="btn-add-key"
              onClick={() => {
                setShowAddModal(true);
                setVerifyResult(null);
              }}
            >
              <Plus size={18} />
              Add API Key
            </button>
          </div>

          {/* Top Quota Overview Cards */}
          <div className="metrics-row">
            <div className="metric-card">
              <div className="metric-icon bg-blue">
                <Key size={22} />
              </div>
              <div>
                <p className="metric-label">Google Gemini Pooled Daily Requests</p>
                <h3 className="metric-val">{quotas?.gemini?.pooled_daily_requests?.toLocaleString() || 0} Req/Day</h3>
                <p className="metric-sub text-green">100% Free Tier ({quotas?.gemini?.total_keys || 0} Pooled Keys)</p>
              </div>
            </div>

            <div className="metric-card">
              <div className="metric-icon bg-purple">
                <Brain size={22} />
              </div>
              <div>
                <p className="metric-label">Gemini Context Window / Key</p>
                <h3 className="metric-val">1,000,000 Tokens</h3>
                <p className="metric-sub text-blue">Massive 1M token memory per prompt</p>
              </div>
            </div>

            <div className="metric-card">
              <div className="metric-icon bg-amber">
                <ShieldCheck size={22} />
              </div>
              <div>
                <p className="metric-label">OpenRouter Free Requests Left Today</p>
                <h3 className="metric-val">{quotas?.openrouter?.total_free_requests_remaining_today || 0} Left</h3>
                <p className="metric-sub">Across {quotas?.openrouter?.total_keys || 0} Connected Keys</p>
              </div>
            </div>

            <div className="metric-card">
              <div className="metric-icon bg-red">
                <AlertCircle size={22} />
              </div>
              <div>
                <p className="metric-label">OpenRouter Paid Balance</p>
                <h3 className="metric-val">${quotas?.openrouter?.total_paid_credits_usd?.toFixed(2) || "0.00"} USD</h3>
                <p className="metric-sub text-amber">Paid models (Claude) require balance</p>
              </div>
            </div>
          </div>

          {/* Section 1: Google Gemini Keys */}
          <div className="keys-section">
            <div className="section-title-row">
              <h3 className="section-title">
                <Server size={18} className="text-blue" />
                Google AI Studio Keys (High-Speed Free Primary Tier)
              </h3>
              <div className="title-actions">
                <span className="badge-count">{quotas?.gemini?.total_keys || 0} Keys Active</span>
                <button 
                  className="btn-add-mini"
                  onClick={() => {
                    setNewKeyProvider("gemini");
                    setShowAddModal(true);
                    setVerifyResult(null);
                  }}
                  title="Add another Google Gemini Key"
                >
                  <Plus size={14} /> Add Gemini Key
                </button>
              </div>
            </div>

            <div className="keys-table-container">
              <table className="keys-table">
                <thead>
                  <tr>
                    <th>Key Identifier</th>
                    <th>Env Variable</th>
                    <th>Rate Limit</th>
                    <th>Daily Quota</th>
                    <th>Token Window</th>
                    <th>Pricing</th>
                    <th>Status</th>
                    <th style={{ textAlign: "center" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {quotas?.gemini?.keys?.map((k) => (
                    <tr key={k.key_index}>
                      <td>
                        <span className="key-code">{k.key_masked}</span>
                      </td>
                      <td>
                        <code className="env-tag">{k.env_var}</code>
                      </td>
                      <td>{k.rpm_limit} Requests / Min</td>
                      <td><strong>1,500 Requests / Day</strong></td>
                      <td>1,000,000 Tokens</td>
                      <td><span className="text-green font-bold">$0.00 (Permanent Free)</span></td>
                      <td>
                        <span className="status-tag status-active">
                          <CheckCircle2 size={13} /> Active
                        </span>
                      </td>
                      <td style={{ textAlign: "center" }}>
                        <button 
                          className="btn-delete-action"
                          title={`Delete ${k.env_var}`}
                          onClick={() => setDeleteTarget({ env_var: k.env_var, key_masked: k.key_masked, provider: "Google AI Studio" })}
                        >
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {(!quotas?.gemini?.keys || quotas.gemini.keys.length === 0) && (
                    <tr>
                      <td colSpan={8} className="empty-row">No Google AI Studio keys configured. Click "+ Add Gemini Key" to add one.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Section 2: OpenRouter Keys */}
          <div className="keys-section">
            <div className="section-title-row">
              <h3 className="section-title">
                <Key size={18} className="text-purple" />
                OpenRouter API Keys (Free Tier & Credit Breakdown)
              </h3>
              <div className="title-actions">
                <span className="badge-count">{quotas?.openrouter?.total_keys || 0} Keys Loaded</span>
                <button 
                  className="btn-add-mini"
                  onClick={() => {
                    setNewKeyProvider("openrouter");
                    setShowAddModal(true);
                    setVerifyResult(null);
                  }}
                  title="Add another OpenRouter Key"
                >
                  <Plus size={14} /> Add OpenRouter Key
                </button>
              </div>
            </div>

            <div className="keys-table-container">
              <table className="keys-table">
                <thead>
                  <tr>
                    <th>Key Label</th>
                    <th>Env Variable</th>
                    <th>Free Daily Requests (Remaining)</th>
                    <th>Tier</th>
                    <th>Paid Credits ($ USD)</th>
                    <th>Lifetime Usage</th>
                    <th>Connection</th>
                    <th style={{ textAlign: "center" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {quotas?.openrouter?.keys?.map((k, i) => (
                    <tr key={i}>
                      <td>
                        <span className="key-code">{k.key_masked}</span>
                      </td>
                      <td>
                        <code className="env-tag">{k.env_var}</code>
                      </td>
                      <td>
                        <div className="quota-bar-wrapper">
                          <div className="quota-text">
                            <strong>{k.free_daily_remaining}</strong> / {k.free_daily_limit} reqs remaining
                          </div>
                          <div className="progress-bar">
                            <div 
                              className="progress-fill" 
                              style={{ width: `${(k.free_daily_remaining / (k.free_daily_limit || 50)) * 100}%` }}
                            ></div>
                          </div>
                        </div>
                      </td>
                      <td>
                        <span className="tier-pill">{k.is_free_tier ? "Free Tier" : "Pro Tier"}</span>
                      </td>
                      <td>
                        <span className={k.paid_credits_usd > 0 ? "text-green" : "text-slate"}>
                          ${k.paid_credits_usd?.toFixed(4)}
                        </span>
                      </td>
                      <td>${k.usage_usd?.toFixed(5)}</td>
                      <td>
                        <span className="status-tag status-active">
                          <CheckCircle2 size={13} /> Ready
                        </span>
                      </td>
                      <td style={{ textAlign: "center" }}>
                        <button 
                          className="btn-delete-action"
                          title={`Delete ${k.env_var}`}
                          onClick={() => setDeleteTarget({ env_var: k.env_var, key_masked: k.key_masked, provider: "OpenRouter" })}
                        >
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {(!quotas?.openrouter?.keys || quotas.openrouter.keys.length === 0) && (
                    <tr>
                      <td colSpan={8} className="empty-row">No OpenRouter keys configured. Click "+ Add OpenRouter Key" to add one.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Section 3: Specialized Providers (Groq & NVIDIA) */}
          <div className="keys-section">
            <div className="section-title-row">
              <h3 className="section-title">
                <Cpu size={18} className="text-amber" />
                Specialized Fast Inference Providers (Groq & NVIDIA NIM)
              </h3>
            </div>

            <div className="keys-table-container">
              <table className="keys-table">
                <thead>
                  <tr>
                    <th>Provider</th>
                    <th>Env Variable</th>
                    <th>Configured Key</th>
                    <th>Speed / Specialty</th>
                    <th>Tier</th>
                    <th>Status</th>
                    <th style={{ textAlign: "center" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {quotas?.other_providers?.map((p, idx) => (
                    <tr key={idx}>
                      <td><strong>{p.provider}</strong></td>
                      <td><code className="env-tag">{p.env_var}</code></td>
                      <td><span className="key-code">{p.key_masked}</span></td>
                      <td>{p.speed}</td>
                      <td><span className="tier-pill">{p.tier}</span></td>
                      <td>
                        {p.configured ? (
                          <span className="status-tag status-active">
                            <CheckCircle2 size={13} /> Active
                          </span>
                        ) : (
                          <span className="status-tag status-inactive">
                            <AlertCircle size={13} /> Not Set
                          </span>
                        )}
                      </td>
                      <td style={{ textAlign: "center" }}>
                        {p.configured ? (
                          <button 
                            className="btn-delete-action"
                            title={`Delete ${p.env_var}`}
                            onClick={() => setDeleteTarget({ env_var: p.env_var, key_masked: p.key_masked, provider: p.provider })}
                          >
                            <Trash2 size={14} />
                          </button>
                        ) : (
                          <button 
                            className="btn-add-mini"
                            onClick={() => {
                              setNewKeyProvider(p.provider.toLowerCase().includes("groq") ? "groq" : "nvidia");
                              setShowAddModal(true);
                              setVerifyResult(null);
                            }}
                          >
                            <Plus size={13} /> Connect
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ── Add Key Modal ────────────────────────────────────────────────────── */}
      {showAddModal && (
        <div className="modal-backdrop" onClick={() => !addingKey && setShowAddModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-header-info">
                <div className="modal-icon-badge">
                  <Plus size={20} className="text-blue" />
                </div>
                <div>
                  <h3 className="modal-title">Add New API Key</h3>
                  <p className="modal-subtitle">Connect a key to instantly expand the gateway's pooled quota</p>
                </div>
              </div>
              <button 
                className="modal-close-btn"
                onClick={() => setShowAddModal(false)}
                disabled={addingKey || verifying}
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleAddKey} className="modal-form">
              {/* Provider Selection */}
              <div className="form-group">
                <label className="form-label">Select Provider</label>
                <div className="provider-options-grid">
                  {[
                    { id: "gemini", name: "Google AI Studio", desc: "1,500 req/day • 1M Context • 100% Free", icon: Server },
                    { id: "openrouter", name: "OpenRouter", desc: "Free & paid models, pooled daily quota", icon: Key },
                    { id: "groq", name: "Groq Cloud", desc: "Ultra-fast inference (Llama, Mixtral)", icon: Zap },
                    { id: "nvidia", name: "NVIDIA NIM", desc: "Nemotron & open weights catalog", icon: Cpu }
                  ].map(p => {
                    const PIcon = p.icon;
                    const isSel = newKeyProvider === p.id;
                    return (
                      <div 
                        key={p.id}
                        className={`provider-option-card ${isSel ? 'provider-option-selected' : ''}`}
                        onClick={() => {
                          setNewKeyProvider(p.id);
                          setVerifyResult(null);
                        }}
                      >
                        <div className="option-top">
                          <PIcon size={18} className={isSel ? 'text-blue' : 'text-muted'} />
                          <span className="option-name">{p.name}</span>
                          {isSel && <CheckCircle2 size={16} className="text-blue ml-auto" />}
                        </div>
                        <span className="option-desc">{p.desc}</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Key Input */}
              <div className="form-group">
                <label className="form-label">
                  <span>API Key Secret</span>
                  <span className="label-hint">Stored safely in local gateway/.env</span>
                </label>
                <div className="input-wrapper">
                  <input 
                    type={showKeySecret ? "text" : "password"}
                    className="form-input"
                    placeholder={
                      newKeyProvider === "gemini" ? "AQ.Ab8... or AIzaSy..." :
                      newKeyProvider === "openrouter" ? "sk-or-v1-..." :
                      newKeyProvider === "groq" ? "gsk_..." : "nvapi-..."
                    }
                    value={newKeyValue}
                    onChange={(e) => {
                      setNewKeyValue(e.target.value);
                      setVerifyResult(null);
                    }}
                    required
                  />
                  <button 
                    type="button" 
                    className="btn-toggle-secret"
                    onClick={() => setShowKeySecret(!showKeySecret)}
                    title={showKeySecret ? "Hide key" : "Show key"}
                  >
                    {showKeySecret ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              {/* Verify & Live Test Row */}
              <div className="form-checkbox-row">
                <label className="checkbox-label">
                  <input 
                    type="checkbox"
                    checked={verifyBeforeAdd}
                    onChange={(e) => setVerifyBeforeAdd(e.target.checked)}
                  />
                  <span>Verify key validity before saving</span>
                </label>
                
                <button
                  type="button"
                  className="btn-verify-now"
                  onClick={handleVerifyKey}
                  disabled={verifying || !newKeyValue.trim()}
                >
                  {verifying ? (
                    <>
                      <RefreshCw size={13} className="spin" />
                      Testing Key...
                    </>
                  ) : (
                    <>
                      <Sparkles size={13} />
                      Test Live Connection
                    </>
                  )}
                </button>
              </div>

              {/* Verification Feedback Banner */}
              {verifyResult && (
                <div className={`verification-badge ${verifyResult.valid ? 'verify-success' : 'verify-error'}`}>
                  {verifyResult.valid ? (
                    <>
                      <CheckCircle2 size={16} className="text-green flex-shrink-0" />
                      <div>
                        <strong>Connection Valid:</strong> {verifyResult.message || "Key authenticated successfully!"}
                      </div>
                    </>
                  ) : (
                    <>
                      <AlertCircle size={16} className="text-red flex-shrink-0" />
                      <div>
                        <strong>Connection Failed:</strong> {verifyResult.error || "The key was rejected by provider."}
                      </div>
                    </>
                  )}
                </div>
              )}

              {/* Modal Actions */}
              <div className="modal-footer">
                <button 
                  type="button" 
                  className="btn-modal-cancel" 
                  onClick={() => setShowAddModal(false)}
                  disabled={addingKey}
                >
                  Cancel
                </button>
                <button 
                  type="submit" 
                  className="btn-modal-submit"
                  disabled={addingKey || verifying}
                >
                  {addingKey ? (
                    <>
                      <RefreshCw size={15} className="spin" />
                      Adding to Pool...
                    </>
                  ) : (
                    <>
                      <Plus size={16} />
                      Save & Add to Pool
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ── Delete Confirmation Modal ────────────────────────────────────────── */}
      {deleteTarget && (
        <div className="modal-backdrop" onClick={() => !deletingKey && setDeleteTarget(null)}>
          <div className="modal-card modal-confirm-card" onClick={(e) => e.stopPropagation()}>
            <div className="confirm-icon-box">
              <AlertTriangle size={30} className="text-red" />
            </div>
            <h3 className="confirm-title">Remove API Key?</h3>
            <p className="confirm-message">
              Are you sure you want to remove <code className="confirm-code">{deleteTarget.key_masked}</code>?
            </p>
            <div className="confirm-details-box">
              <div className="detail-item">
                <span>Provider Service:</span>
                <strong>{deleteTarget.provider}</strong>
              </div>
              <div className="detail-item">
                <span>Environment Variable:</span>
                <code className="env-tag">{deleteTarget.env_var}</code>
              </div>
              <div className="detail-item">
                <span>Immediate Effect:</span>
                <span className="text-amber">Key will be permanently deleted from .env and the active gateway pool.</span>
              </div>
            </div>
            <div className="modal-footer">
              <button 
                type="button" 
                className="btn-modal-cancel"
                onClick={() => setDeleteTarget(null)}
                disabled={deletingKey}
              >
                Cancel
              </button>
              <button 
                type="button" 
                className="btn-confirm-delete"
                onClick={handleConfirmDelete}
                disabled={deletingKey}
              >
                {deletingKey ? (
                  <>
                    <RefreshCw size={15} className="spin" />
                    Deleting...
                  </>
                ) : (
                  <>
                    <Trash2 size={16} />
                    Yes, Delete Key
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Toast Floating Alert ──────────────────────────────────────────────── */}
      {toast && (
        <div className={`toast-notification toast-${toast.type}`}>
          {toast.type === "success" ? <CheckCircle2 size={18} /> : <AlertCircle size={18} />}
          <span>{toast.message}</span>
          <button className="toast-close" onClick={() => setToast(null)}>
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
