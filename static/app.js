const $ = (id) => document.getElementById(id);
const csrf = document.querySelector('meta[name="csrf"]').content;
let docs = [], selected = null, busy = false;

async function api(url, options = {}) {
  options.headers = { "X-CSRF-Token": csrf, ...(options.headers || {}) };
  const res = await fetch(url, options);
  if (res.status === 401) location.href = "/login";
  const data = res.status === 204 ? {} : await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Something went wrong. Refresh and try again.");
  return data;
}

// textContent is used everywhere, so file text can never run as HTML.
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => ($("toast").hidden = true), 6000);
}

function renderDocs() {
  const list = $("docs");
  list.replaceChildren();
  const rows = [{ id: null, name: "All documents" }, ...docs];
  for (const d of rows) {
    const li = el("li", d.id === selected ? "active" : "");
    const pick = el("button", "pick", d.name);
    pick.title = d.name;
    pick.onclick = () => { selected = d.id; renderDocs(); $("sidebar").classList.remove("open"); };
    li.append(pick);
    if (d.id !== null) {
      const del = el("button", "del", "×");
      del.setAttribute("aria-label", "Delete " + d.name);
      del.onclick = async () => {
        if (!confirm(`Delete "${d.name}"?`)) return;
        try {
          await api(`/api/documents/${d.id}`, { method: "DELETE" });
          docs = docs.filter((x) => x.id !== d.id);
          if (selected === d.id) selected = null;
          renderDocs();
        } catch (e) { toast(e.message); }
      };
      li.append(del);
    }
    list.append(li);
  }
  $("scope").textContent = rows.find((d) => d.id === selected).name;
}

function addMessage(role, content, sources = []) {
  $("messages").querySelector(".empty")?.remove();
  const box = el("div", "msg " + role);
  box.append(el("div", "bubble", content));
  if (sources && sources.length) {
    const wrap = el("div", "sources");
    sources.forEach((s, i) => {
      const item = el("details");
      item.append(el("summary", "", `[${i + 1}] ${s.document} · p.${s.page}`), el("p", "", s.text));
      wrap.append(item);
    });
    box.append(wrap);
  }
  $("messages").append(box);
  $("messages").scrollTop = $("messages").scrollHeight;
  return box;
}

function showEmpty() {
  const box = el("div", "empty");
  box.append(el("h3", "", "What would you like to know?"),
             el("p", "", "Upload a document, then ask a question or try one of these."));
  for (const q of ["Summarise this document", "What are the key points?", "List important dates"]) {
    const chip = el("button", "chip", q);
    chip.onclick = () => { $("question").value = q; $("ask").requestSubmit(); };
    box.append(chip);
  }
  $("messages").replaceChildren(box);
}

async function upload(file) {
  if (!file) return;
  const drop = $("drop");
  drop.classList.add("loading");
  drop.querySelector("strong").textContent = "Reading document…";
  const body = new FormData();
  body.append("file", file);
  try {
    const doc = await api("/api/documents", { method: "POST", body });
    docs.unshift(doc);
    selected = doc.id;
    renderDocs();
  } catch (e) { toast(e.message); }
  drop.classList.remove("loading");
  drop.querySelector("strong").textContent = "+ Upload document";
  $("file").value = "";
}

$("file").onchange = (e) => upload(e.target.files[0]);
$("drop").onkeydown = (e) => { if (e.key === "Enter") $("file").click(); };
$("drop").ondragover = (e) => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = (e) => { e.preventDefault(); $("drop").classList.remove("over"); upload(e.dataTransfer.files[0]); };
$("menu").onclick = () => $("sidebar").classList.toggle("open");

$("question").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("ask").requestSubmit(); }
};

$("ask").onsubmit = async (e) => {
  e.preventDefault();
  const question = $("question").value.trim();
  if (!question || busy) return;
  busy = true;
  $("send").disabled = true;
  $("question").value = "";
  const mine = addMessage("user", question);
  const waiting = addMessage("assistant", "Searching your documents…");
  waiting.classList.add("thinking");
  try {
    const data = await api("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, document_id: selected }),
    });
    waiting.remove();
    addMessage("assistant", data.answer, data.sources);
  } catch (err) {
    mine.remove();
    waiting.remove();
    $("question").value = question;
    toast(err.message);
  }
  busy = false;
  $("send").disabled = false;
};

$("clear").onclick = async () => {
  if (!confirm("Clear the whole chat?")) return;
  try { await api("/api/messages", { method: "DELETE" }); showEmpty(); }
  catch (e) { toast(e.message); }
};

(async () => {
  try {
    const state = await api("/api/state");
    docs = state.documents;
    renderDocs();
    showEmpty();
    state.messages.forEach((m) => addMessage(m.role, m.content, m.sources));
  } catch (e) { toast(e.message); }
})();
