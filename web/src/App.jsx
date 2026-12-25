import { useEffect, useRef, useState } from "react";
import "./styles.css";

const API_BASE = (import.meta.env.VITE_API_BASE || "http://localhost:8000").replace(/\/+$/, "");

function getTimeContext() {
  const istHour = new Date(
    new Date().toLocaleString("en-US", { timeZone: "Asia/Kolkata" })
  ).getHours();

  if (istHour < 11) {
    return {
      label: "Morning Breakfast",
      prompts: [
        "Light veg breakfast under ₹250",
        "Idli or dosa near Bengaluru, no peanuts",
        "Bhai nashta ke liye kuch veg under ₹200",
        "Tiffin ki emaina veg dish cheppu under ₹250",
      ],
    };
  }
  if (istHour < 16) {
    return {
      label: "Lunch Specials",
      prompts: [
        "Jain thali in Bengaluru under ₹400",
        "Spicy veg lunch under ₹300, no peanuts",
        "Bhai lunch ke liye veg biryani under ₹300",
        "Lunch ki manchi veg meal chupinchu under ₹350",
      ],
    };
  }
  if (istHour < 20) {
    return {
      label: "Evening Snacks",
      prompts: [
        "Crispy veg snack under ₹250, 30 min",
        "No-peanut evening bites in Bengaluru",
        "Bhai shaam ke liye kuch spicy under ₹250",
        "Evening snack ki emaina veg item under ₹200",
      ],
    };
  }
  return {
    label: "Late-Night Cravings",
    prompts: [
      "Veg comfort dinner under ₹350, no peanuts",
      "Swap for something less spicy",
      "Bhai raat ke liye spicy veg under ₹300, jaldi bhejo",
      "Night dinner ki light veg item cheppu under ₹300",
    ],
  };
}

function formatText(text) {
  return (text || "").replace(/\*\*/g, "");
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("tg_token") || "");
  const [profile, setProfile] = useState({
    diet: "veg",
    allergens: "peanuts",
    city: "Bengaluru",
    budget: 300,
  });
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hi! Tell me what you want to order—I respect your diet, allergens, city, and budget, and I always show a preview before placing an order.",
    },
  ]);
  const [toolTrace, setToolTrace] = useState([]);
  const [cart, setCart] = useState(null);
  const [preview, setPreview] = useState(null);
  const [activeOrder, setActiveOrder] = useState(null);
  const [input, setInput] = useState("");
  const [sessionId] = useState("genie-main");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [listening, setListening] = useState(false);
  const [voiceOut, setVoiceOut] = useState(true);

  const timeContext = getTimeContext();

  const messagesEndRef = useRef(null);
  const recognitionRef = useRef(null);
  const lastSpokenIdxRef = useRef(-1);

  const speechSupported =
    typeof window !== "undefined" &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  function speakText(text) {
    if (!voiceOut || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const clean = formatText(text).trim();
    if (!clean) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(clean);
    utter.lang = "en-IN";
    utter.rate = 1.02;
    window.speechSynthesis.speak(utter);
  }

  function toggleMic() {
    if (!speechSupported || !token || busy) return;

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    const rec = new SpeechRec();
    rec.lang = "en-IN";
    rec.interimResults = true;
    rec.maxAlternatives = 1;

    let finalTranscript = "";
    setError("");
    setListening(true);

    rec.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalTranscript += transcript;
        } else {
          interim += transcript;
        }
      }
      setInput((finalTranscript + interim).trim());
    };

    rec.onerror = (event) => {
      setError(`Mic error: ${event.error || "could not capture speech"}`);
      setListening(false);
    };

    rec.onend = () => {
      setListening(false);
      const spoken = finalTranscript.trim();
      if (spoken) {
        sendMessage(spoken);
      }
    };

    recognitionRef.current = rec;
    rec.start();
  }

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, preview]);

  useEffect(() => {
    if (busy || !voiceOut) return;
    const lastIdx = messages.length - 1;
    if (lastIdx <= 0 || lastIdx === lastSpokenIdxRef.current) return;
    const lastMsg = messages[lastIdx];
    if (lastMsg?.role === "assistant" && lastMsg.text?.trim()) {
      lastSpokenIdxRef.current = lastIdx;
      speakText(lastMsg.text);
    }
  }, [busy, messages, voiceOut]);

  async function refreshCart(authToken = token) {
    if (!authToken) return;
    const res = await fetch(`${API_BASE}/api/cart`, {
      headers: { Authorization: `Bearer ${authToken}` },
    });
    if (res.ok) setCart(await res.json());
  }

  async function createEvalSession(e) {
    e?.preventDefault();
    setError("");
    try {
      const allergens = profile.allergens
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await fetch(`${API_BASE}/api/eval/token`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          diet: profile.diet,
          allergens,
          city: profile.city,
          budget: Number(profile.budget) || 500,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.token) {
        throw new Error(data.detail || `Token failed (${res.status})`);
      }
      localStorage.setItem("tg_token", data.token);
      setToken(data.token);
      setPreview(null);
      setActiveOrder(null);
      setToolTrace([]);
      lastSpokenIdxRef.current = -1;
      await refreshCart(data.token);
    } catch (err) {
      setError(err?.message || "Could not create session token");
    }
  }

  useEffect(() => {
    if (token) refreshCart(token).catch(() => {});
  }, [token]);

  useEffect(() => {
    if (!token || !activeOrder?.order_id) return;
    if (activeOrder.status === "DELIVERED" || activeOrder.status === "CANCELLED") return;
    const id = setInterval(async () => {
      const res = await fetch(`${API_BASE}/api/orders/${activeOrder.order_id}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) setActiveOrder(await res.json());
    }, 5000);
    return () => clearInterval(id);
  }, [token, activeOrder]);

  async function sendMessage(textOverride) {
    const text = (textOverride ?? input).trim();
    if (!text || !token || busy) return;
    setBusy(true);
    setError("");
    if (!textOverride) setInput("");

    setMessages((prev) => [...prev, { role: "user", text }]);
    let assistantIdx = null;
    setMessages((prev) => {
      assistantIdx = prev.length;
      return [...prev, { role: "assistant", text: "" }];
    });

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 60000);

    try {
      const res = await fetch(`${API_BASE}/api/agent/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message: text, session_id: sessionId }),
        signal: controller.signal,
      });
      if (!res.ok || !res.body) {
        const bodyText = await res.text().catch(() => "");
        throw new Error(bodyText || `Stream failed (${res.status})`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let currentEvent = "message";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            currentEvent = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            const payload = JSON.parse(line.slice(6));
            if (currentEvent === "tool_call") {
              setToolTrace((prev) => [
                ...prev,
                { id: `${Date.now()}-${prev.length}`, tool: payload.tool, args: payload.args },
              ]);
            } else if (currentEvent === "tool_result") {
              setToolTrace((prev) => {
                const copy = [...prev];
                for (let i = copy.length - 1; i >= 0; i--) {
                  if (copy[i].tool === payload.tool && !copy[i].result) {
                    copy[i] = { ...copy[i], result: payload.result };
                    break;
                  }
                }
                return copy;
              });
              if (payload.result?.order_id) {
                setActiveOrder(payload.result);
                setPreview(null);
              }
            } else if (currentEvent === "preview") {
              setPreview(payload);
            } else if (currentEvent === "error") {
              setError(payload.message || "Agent error");
            } else if (currentEvent === "message") {
              setMessages((prev) => {
                const copy = [...prev];
                if (assistantIdx !== null && copy[assistantIdx]) {
                  copy[assistantIdx] = { ...copy[assistantIdx], text: payload.text || "" };
                }
                return copy;
              });
            }
          }
        }
      }
    } catch (err) {
      const msg = err?.name === "AbortError" ? "Request timed out after 60s" : err?.message || "Chat failed";
      setError(msg);
      setMessages((prev) => {
        const copy = [...prev];
        if (assistantIdx !== null && copy[assistantIdx] && !copy[assistantIdx].text) {
          copy[assistantIdx] = { ...copy[assistantIdx], text: "Could not complete response." };
        }
        return copy;
      });
    } finally {
      clearTimeout(timer);
      await refreshCart(token).catch(() => {});
      setBusy(false);
    }
  }

  const subtotal = Number(cart?.subtotal || 0);
  const budget = Number(cart?.budget || profile.budget || 500);
  const budgetPct = Math.min(100, Math.round((subtotal / Math.max(1, budget)) * 100));

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">TG</div>
          <div>
            <h1>Twiggy Genie</h1>
            <span>Guardrailed MCP Food Concierge</span>
          </div>
        </div>

        <form className="profile-bar" onSubmit={createEvalSession}>
          <div className="field">
            <label>Diet</label>
            <select value={profile.diet} onChange={(e) => setProfile({ ...profile, diet: e.target.value })}>
              <option value="veg">veg</option>
              <option value="jain">jain</option>
              <option value="eggetarian">eggetarian</option>
              <option value="nonveg">nonveg</option>
            </select>
          </div>
          <div className="field">
            <label>Allergens</label>
            <input
              value={profile.allergens}
              onChange={(e) => setProfile({ ...profile, allergens: e.target.value })}
              placeholder="peanuts"
              style={{ width: 115 }}
            />
          </div>
          <div className="field">
            <label>City</label>
            <input
              value={profile.city}
              onChange={(e) => setProfile({ ...profile, city: e.target.value })}
              style={{ width: 110 }}
            />
          </div>
          <div className="field">
            <label>Budget ₹</label>
            <input
              type="number"
              value={profile.budget}
              onChange={(e) => setProfile({ ...profile, budget: e.target.value })}
              style={{ width: 82 }}
            />
          </div>
          <button className="btn btn-secondary" type="submit">
            {token ? "New Session" : "Create Session"}
          </button>
          {token && <span className="token-pill">{token.slice(0, 14)}…</span>}
        </form>
      </header>

      {error && <div className="banner-err">{error}</div>}

      <main className="main-grid">
        <section className="card chat-card">
          <div className="chips">
            <span className="token-pill" style={{ flexShrink: 0 }}>
              {timeContext.label}
            </span>
            {timeContext.prompts.map((q) => (
              <button
                key={q}
                type="button"
                className="chip"
                disabled={!token || busy}
                onClick={() => sendMessage(q)}
              >
                {q}
              </button>
            ))}
          </div>

          <div className="messages">
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>
                {formatText(m.text) || (busy && m.role === "assistant" ? "Thinking…" : "")}
              </div>
            ))}
            <div ref={messagesEndRef} />
          </div>

          {preview && (
            <div className="preview-box">
              <div className="preview-head">
                <span>Order Preview · {preview.restaurant_name}</span>
                <span>₹{preview.total_amount} · ETA {preview.estimated_eta_minutes}m</span>
              </div>
              <div style={{ fontSize: 12, color: "var(--muted)" }}>
                Confirmation ID: <code>{preview.confirmation_id}</code>
                {preview.requires_high_value_confirmation && " · High-value order (> ₹2,000)"}
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn btn-primary" disabled={busy} onClick={() => sendMessage("yes")}>
                  Confirm & Place Order
                </button>
                <button className="btn btn-secondary" disabled={busy} onClick={() => setPreview(null)}>
                  Dismiss
                </button>
              </div>
            </div>
          )}

          <div className="composer">
            <button
              type="button"
              className={`btn-voice ${listening ? "listening" : ""}`}
              onClick={toggleMic}
              disabled={!token || busy || !speechSupported}
              title={speechSupported ? "Speak your order" : "Speech recognition not supported in this browser"}
            >
              {listening ? "Listening…" : "Mic"}
            </button>
            <button
              type="button"
              className={`btn-voice ${voiceOut ? "active" : ""}`}
              onClick={() => {
                const next = !voiceOut;
                setVoiceOut(next);
                if (!next && typeof window !== "undefined" && "speechSynthesis" in window) {
                  window.speechSynthesis.cancel();
                }
              }}
              title="Toggle spoken replies"
            >
              {voiceOut ? "Voice On" : "Voice Off"}
            </button>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendMessage()}
              placeholder={token ? "Ask for dishes, filters, edits, or speak…" : "Create a session first…"}
              disabled={!token || busy}
            />
            <button className="btn btn-primary" onClick={() => sendMessage()} disabled={!token || busy}>
              {busy ? "Working…" : "Send"}
            </button>
          </div>
        </section>

        <aside className="rail">
          <section className="card rail-card">
            <h3>
              <span>Live Cart</span>
              <span style={{ fontSize: 12, color: "var(--muted)" }}>₹{subtotal} / ₹{budget}</span>
            </h3>
            {!cart?.items?.length ? (
              <div style={{ fontSize: 13, color: "var(--muted)" }}>Your cart is empty.</div>
            ) : (
              <>
                {cart.items.map((it) => (
                  <div key={it.dish_id} className="cart-row">
                    <span>{it.quantity}× {it.name}</span>
                    <strong>₹{it.line_total}</strong>
                  </div>
                ))}
                <div className={`meter ${subtotal > budget ? "over" : ""}`}>
                  <div style={{ width: `${budgetPct}%` }} />
                </div>
              </>
            )}
          </section>

          {activeOrder && (
            <section className="card rail-card">
              <h3>
                <span>Order Tracker</span>
                <span className="status-badge">{activeOrder.status}</span>
              </h3>
              <div style={{ fontSize: 13 }}>Order: <code>{activeOrder.order_id}</code></div>
              <div style={{ fontSize: 13, color: "var(--muted)", marginTop: 4 }}>
                ETA: ~{activeOrder.eta_minutes} mins
              </div>
            </section>
          )}

          <section className="card rail-card">
            <h3>
              <span>Tool Call Trace</span>
              <span style={{ fontSize: 12, color: "var(--muted)" }}>{toolTrace.length}</span>
            </h3>
            <div className="trace-list">
              {!toolTrace.length ? (
                <div style={{ fontSize: 12, color: "var(--muted)" }}>No tool calls yet.</div>
              ) : (
                toolTrace.map((t) => (
                  <div key={t.id} className="trace-item">
                    <code>{t.tool}</code>
                    <span>({JSON.stringify(t.args)})</span>
                    {t.result && <pre>{JSON.stringify(t.result).slice(0, 240)}</pre>}
                  </div>
                ))
              )}
            </div>
          </section>
        </aside>
      </main>
    </div>
  );
}