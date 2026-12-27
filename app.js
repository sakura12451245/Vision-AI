const $ = (id) => document.getElementById(id);
let chats = [];
try { chats = JSON.parse(localStorage.getItem("chats")) || []; } catch {}
let chat = chats[0], image = null, busy = false;
const images = {};  // фото чата живёт, пока открыта страница

function save() {
  try { localStorage.setItem("chats", JSON.stringify(chats.slice(0, 30))); } catch {}
}
function newChat() {
  if (!chat || chat.messages.length) {
    chat = { id: Date.now(), messages: [] };
    chats.unshift(chat);
  }
  $("side").hidden = true;
  setImage(null);
  draw();
}
function button(text, onclick) {
  const b = document.createElement("button");
  b.textContent = text;
  b.onclick = onclick;
  return b;
}
function draw() {
  $("log").replaceChildren();
  if (!chat.messages.length) {
    $("log").innerHTML = '<p class="hello">Привет! Напиши вопрос или нажми AI Eyes.</p>';
  }
  chat.messages.forEach((m, i) => {
    const box = document.createElement("div");
    box.className = "msg " + m.role;
    if (m.role === "ai" && window.marked && window.DOMPurify) {
      box.innerHTML = DOMPurify.sanitize(marked.parse(m.text), { FORBID_TAGS: ["img"] });
    } else box.textContent = m.text;
    const tools = document.createElement("div");
    tools.className = "tools";
    if (m.role === "ai") {
      tools.append(button("Копировать", () => navigator.clipboard.writeText(m.text)));
      if (i === chat.messages.length - 1) tools.append(button("Проще", () => send("Объясни проще")));
    } else {
      tools.append(button("Изменить", () => {
        if (busy) return;
        $("input").value = m.text;
        chat.messages.splice(i);  // убираем это сообщение и всё после него
        save();
        draw();
      }));
    }
    box.append(tools);
    $("log").append(box);
  });
  $("log").scrollTop = $("log").scrollHeight;
  $("list").replaceChildren(...chats.map((c) => {
    const row = document.createElement("div");
    row.append(
      button(c.messages[0]?.text.slice(0, 40) || "Новый чат", () => {
        if (busy) return;
        chat = c; image = null; $("attach").hidden = true; $("side").hidden = true; draw();
      }),
      button("Удалить", () => {
        if (busy || !confirm("Удалить этот чат?")) return;
        chats = chats.filter((x) => x !== c);
        if (chat === c) { chat = chats[0]; if (!chat) newChat(); }
        save(); draw();
      }));
    return row;
  }));
}
function setImage(data) {
  image = data;
  if (!data) delete images[chat.id];
  $("attach").hidden = !data;
  if (data) $("thumb").src = "data:image/jpeg;base64," + data;
}
async function choose(event) {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  try {
    const img = new Image();
    img.src = URL.createObjectURL(file);
    await img.decode();
    const k = Math.min(1, 1600 / Math.max(img.width, img.height));
    const c = document.createElement("canvas");
    c.width = img.width * k;
    c.height = img.height * k;
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    URL.revokeObjectURL(img.src);
    setImage(c.toDataURL("image/jpeg", 0.85).split(",")[1]);
  } catch { alert("Не получилось открыть фото."); }
}
async function send(text = $("input").value.trim()) {
  if (busy) return;
  if (!text && image) text = "Что передо мной?";
  if (!text) return;
  let password = "";
  try { password = localStorage.getItem("password") || ""; } catch {}
  if (!password) return askPassword();
  const current = chat;
  if (image) images[current.id] = image;
  current.messages.push({ role: "user", text });
  $("input").value = "";
  $("attach").hidden = true;
  busy = $("send").disabled = true;
  draw();
  $("log").append("Думаю...");
  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password, messages: current.messages.slice(-19), image: images[current.id] }),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error);
    current.messages.push({ role: "ai", text: data.text });
    image = null;
    save();
    draw();
  } catch (error) {
    current.messages.pop();
    draw();
    $("input").value = text;
    if (image) $("attach").hidden = false;
    $("log").append(error.message || "Нет связи с сервером.");
  }
  busy = $("send").disabled = false;
}
function askPassword() {
  const p = prompt("Пароль приложения (APP_PASSWORD)");
  if (p) try { localStorage.setItem("password", p); } catch {}
}
for (const q of ["Что передо мной?", "Опиши пространство", "Что это за предмет?", "Сколько это стоит?",
  "Прочитай текст", "Объясни изображение", "Реши задачу по шагам"]) {
  $("quick").append(button(q, () => {
    if (image || images[chat.id]) send(q);
    else { $("input").value = q; alert("Сначала добавь фото: AI Eyes или Фото."); }
  }));
}
$("send").onclick = () => send();
$("new").onclick = () => { if (!busy) newChat(); };
$("menu").onclick = () => ($("side").hidden = !$("side").hidden);
$("settings").onclick = askPassword;
$("remove").onclick = () => setImage(null);
$("camera").onchange = $("gallery").onchange = choose;
if (chat) draw(); else newChat();
