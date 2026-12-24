import { useEffect, useState } from "react";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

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
      text: "Hi! Tell me what you want to order—I respect your diet, allergens, city, and budget, and I will always show a preview before placing an order.",
    },
  ]);
  const [toolTrace, setToolTrace] = useState([]);
  const [cart, setCart] = useState(null);
  const [preview, setPreview] = useState(null);
  const [activeOrder, setActiveOrder] = useState(null);
  const [input, setInput] = useState("");
  const [sessionId] = useState("genie-main");
  const [busy, setBusy] = useState(false);

  async function refreshCart(authToken = token) {
    if (!authToken) return;
    const res = await fetch(`${API_BASE}/api/cart`, {
      headers: { Authorization: `Bearer ${authToken}` },
    });
    if (res.ok) setCart(await res.json());
  }

  async function createEvalSession(e) {
    e?.preventDefault();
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
    const data = await res.json();
    if (res.ok && data.token) {
      localStorage.setItem("tg_token", data.token);
      setToken(data.token);
      setPreview(null);
      setActiveOrder(null);
      setToolTrace([]);
      await refreshCart(data.token);
    }
  }

  useEffect(() => {
    if (token) refreshCart(token);
  }, [token]);

  useEffect(() => {
    if (!token || !activeOrder?.order_id) return;
    if (activeOrder.status === "DELIVERED" || activeOrder.status === "CANCELLED") return;
    const id = setInterval(async () => {
      const res = await fetch(`${API_BASE}/api/orders/${activeOrder.order_id}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const latest = await res.json();
        setActiveOrder(latest);
      }
    }, 5000);
    return () => clearInterval(id);
  }, [token, activeOrder]);

  async function sendMessage(textOverride) {
    const text = (textOverride ?? input).trim();
    if (!text || !token || busy) return;
    setBusy(true);
    if (!textOverride) setInput("");

    setMessages((prev) => [...prev, { role: "user", text }]);
    let assistantIdx = null;
    setMessages((prev) => {
      assistantIdx = prev.length;
      return [...prev, { role: "assistant", text: "" }];
    });

    const res = await fetch(`${API_BASE}/api/agent/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ message: text, session_id: sessionId }),
    });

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

    await refreshCart(token);
    setBusy(false);
  }

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", maxWidth: 1200, margin: "0 auto", padding: 16 }}>
      <h2>Twiggy Genie</h2>

      <form onSubmit={createEvalSession} style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
        <select value={profile.diet} onChange={(e) => setProfile({ ...profile, diet: e.target.value })}>
          <option value="veg">veg</option>
          <option value="jain">jain</option>
          <option value="eggetarian">eggetarian</option>
          <option value="nonveg">nonveg</option>
        </select>
        <input
          placeholder="allergens (comma sep)"
          value={profile.allergens}
          onChange={(e) => setProfile({ ...profile, allergens: e.target.value })}
        />
        <input
          placeholder="city"
          value={profile.city}
          onChange={(e) => setProfile({ ...profile, city: e.target.value })}
        />
        <input
          type="number"
          placeholder="budget"
          value={profile.budget}
          onChange={(e) => setProfile({ ...profile, budget: e.target.value })}
          style={{ width: 90 }}
        />
        <button type="submit">{token ? "New Eval Token" : "Create Token"}</button>
        {token && <span style={{ fontSize: 12, opacity: 0.75 }}>Token: {token.slice(0, 18)}...</span>}
      </form>

      <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16 }}>
        <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12 }}>
          <div style={{ height: 380, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
            {messages.map((m, i) => (
              <div
                key={i}
                style={{
                  alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                  background: m.role === "user" ? "#e8f0fe" : "#f5f5f5",
                  padding: "8px 12px",
                  borderRadius: 8,
                  maxWidth: "85%",
                  whiteSpace: "pre-wrap",
                }}
              >
                <strong>{m.role}:</strong> {m.text}
              </div>
            ))}
          </div>

          {preview && (
            <div style={{ border: "1px solid #f0ad4e", background: "#fff9eb", padding: 10, borderRadius: 8, marginTop: 8 }}>
              <strong>Order Preview ({preview.confirmation_id})</strong>
              <div>Restaurant: {preview.restaurant_name} | Total: ₹{preview.total_amount} | ETA: {preview.estimated_eta_minutes}m</div>
              {preview.requires_high_value_confirmation && (
                <div style={{ color: "#b45309", fontWeight: 600 }}>Above ₹2,000 — please confirm carefully.</div>
              )}
              <button onClick={() => sendMessage("yes")} disabled={busy} style={{ marginTop: 6 }}>
                Confirm Order (yes)
              </button>
            </div>
          )}

          <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendMessage()}
              placeholder="e.g. spicy veg under ₹300, no peanuts, 30 min"
              style={{ flex: 1, padding: 8 }}
            />
            <button onClick={() => sendMessage()} disabled={busy || !token}>
              {busy ? "Thinking..." : "Send"}
            </button>
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12 }}>
            <h4>Live Cart</h4>
            {!cart || cart.items?.length === 0 ? (
              <div style={{ fontSize: 13, opacity: 0.7 }}>Cart is empty</div>
            ) : (
              <>
                {cart.items.map((it) => (
                  <div key={it.dish_id} style={{ fontSize: 13, marginBottom: 4 }}>
                    {it.quantity}× {it.name} — ₹{it.line_total}
                  </div>
                ))}
                <hr />
                <div>Subtotal: ₹{cart.subtotal} (Budget: ₹{cart.budget})</div>
              </>
            )}
          </div>

          {activeOrder && (
            <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12 }}>
              <h4>Order Status</h4>
              <div>ID: {activeOrder.order_id}</div>
              <div>Status: <strong>{activeOrder.status}</strong></div>
              <div>ETA: {activeOrder.eta_minutes} mins</div>
            </div>
          )}

          <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12 }}>
            <h4>Tool Call Trace</h4>
            <div style={{ maxHeight: 220, overflowY: "auto", fontSize: 12 }}>
              {toolTrace.map((t) => (
                <div key={t.id} style={{ borderBottom: "1px solid #eee", padding: "6px 0" }}>
                  <div><strong>{t.tool}</strong>({JSON.stringify(t.args)})</div>
                  {t.result && <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>{JSON.stringify(t.result).slice(0, 220)}</pre>}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}