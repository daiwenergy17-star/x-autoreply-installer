// THE METRIC CHAT - Unified Inbox

let inboxConversations = [];
let selectedConversationId = null;
let unreadOnly = false;

async function loadConversations() {
  const list = document.getElementById("conversation-list");
  list.innerHTML = `<div class="empty">กำลังโหลด...</div>`;
  try {
    const url = `/conversations?workspace_id=${encodeURIComponent(WORKSPACE_ID)}&unread_only=${unreadOnly}`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    inboxConversations = data.conversations || [];
    renderConversations();
  } catch (error) {
    list.innerHTML = `<div class="error">${safe(error.message)}</div>`;
  }
}

function renderConversations() {
  const list = document.getElementById("conversation-list");
  const search = document.getElementById("inbox-search").value.trim().toLowerCase();
  const filtered = inboxConversations.filter(item => {
    const text = [item.title, item.platform, item.last_message, item.last_sender].join(" ").toLowerCase();
    return text.includes(search);
  }).sort((a, b) => Number(Boolean(b.is_pinned)) - Number(Boolean(a.is_pinned)));
  if (!filtered.length) {
    list.innerHTML = `<div class="empty">ไม่พบบทสนทนา</div>`;
    return;
  }
  list.innerHTML = filtered.map(item => {
    const active = item.id === selectedConversationId ? " active" : "";
    const unread = Number(item.unread_count || 0);
    return `<button type="button" class="conversation-item${active}" data-conversation-id="${safe(item.id)}">
      <div class="conversation-top">
        <strong>${item.is_pinned ? "📌 " : ""}${safe(item.title || "ไม่มีชื่อ")}</strong>
        ${unread ? `<span class="unread-badge">${unread}</span>` : ""}
      </div>
      <div class="conversation-meta">${safe(item.platform || "unknown")} · ${Number(item.message_count || 0)} ข้อความ</div>
      <div class="conversation-preview">${safe(item.last_message || "ยังไม่มีข้อความ")}</div>
    </button>`;
  }).join("");
}

async function openConversation(id) {
  selectedConversationId = id;
  renderConversations();
  const item = inboxConversations.find(x => x.id === id);
  const header = document.getElementById("chat-header");
  const messagesBox = document.getElementById("chat-messages");
  header.innerHTML = `
    <div class="chat-header-info">
      <div class="chat-header-title">${safe(item?.title || "บทสนทนา")}</div>
      <div class="chat-header-meta">${safe(item?.platform || "")}</div>
    </div>
    <div class="chat-header-actions">
        <button type="button" id="pin-chat-button">${item?.is_pinned ? "เลิกปักหมุด" : "📌 ปักหมุด"}</button>
      <button type="button" id="rename-chat-button">เปลี่ยนชื่อ</button>
      <button type="button" id="delete-chat-button" class="delete-chat-button">ลบแชต</button>
    </div>`;
    document.getElementById("pin-chat-button").addEventListener("click", toggleConversationPin);
  document.getElementById("rename-chat-button").addEventListener("click", renameConversation);
  document.getElementById("delete-chat-button").addEventListener("click", deleteConversation);
  messagesBox.innerHTML = `<div class="empty">กำลังโหลดข้อความ...</div>`;
  try {
    const response = await fetch(`/conversations/${encodeURIComponent(id)}/messages`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const messages = await response.json();
    messagesBox.innerHTML = messages.length ? messages.map(msg => `
      <div class="chat-row ${msg.direction === "outbound" ? "outbound" : "inbound"}">
        <div class="chat-bubble">
          <div class="message-sender">${safe(msg.sender || "")}</div>
          <div class="message-content">${safe(msg.content || "")}</div>
          <div class="chat-time">${msg.created_at ? new Date(msg.created_at).toLocaleString("th-TH") : ""}</div>
        </div>
      </div>`).join("") : `<div class="empty">ยังไม่มีข้อความ</div>`;
    messagesBox.scrollTop = messagesBox.scrollHeight;
    if (item && Number(item.unread_count || 0) > 0) {
      await fetch(`/conversations/${encodeURIComponent(id)}/read`, {method: "PATCH"});
      item.unread_count = 0;
      renderConversations();
      await loadDashboard();
    }
  } catch (error) {
    messagesBox.innerHTML = `<div class="error">${safe(error.message)}</div>`;
  }
}

document.getElementById("conversation-list").addEventListener("click", event => {
  const button = event.target.closest("[data-conversation-id]");
  if (button) openConversation(button.dataset.conversationId);
});

document.getElementById("inbox-search").addEventListener("input", renderConversations);

document.getElementById("unread-filter").addEventListener("click", () => {
  unreadOnly = !unreadOnly;
  document.getElementById("unread-filter").textContent = unreadOnly ? "ยังไม่อ่าน" : "ทั้งหมด";
  loadConversations();
});

document.getElementById("inbox-refresh").addEventListener("click", loadConversations);

loadConversations();

document.getElementById("message-form").addEventListener("submit", async event => {
  event.preventDefault();

  const input = document.getElementById("message-input");
  const button = document.getElementById("send-button");
  const status = document.getElementById("send-status");
  const content = input.value.trim();

  if (!selectedConversationId) {
    status.textContent = "กรุณาเลือกบทสนทนาก่อน";
    return;
  }

  if (!content) return;

  button.disabled = true;
  status.textContent = "กำลังบันทึกข้อความ...";

  try {
    const response = await fetch(
      `/messages?conversation_id=${encodeURIComponent(selectedConversationId)}`,
      {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          sender: "You",
          content: content,
          direction: "outbound",
          source_type: "manual"
        })
      }
    );

    if (!response.ok) throw new Error(`HTTP ${response.status}`);

    input.value = "";
    status.textContent = "บันทึกข้อความแล้ว";

    await openConversation(selectedConversationId);
    await loadConversations();

  } catch (error) {
    status.textContent = `ผิดพลาด: ${error.message}`;
  } finally {
    button.disabled = false;
  }
});

// ==================================
// CONVERSATION MANAGEMENT
// ==================================

async function renameConversation() {
  if (!selectedConversationId) return;

  const item = inboxConversations.find(
    x => x.id === selectedConversationId
  );

  if (!item) return;

  const newTitle = prompt("ตั้งชื่อบทสนทนาใหม่:", item.title);

  if (newTitle === null) return;

  const title = newTitle.trim();

  if (!title) {
    alert("กรุณาระบุชื่อบทสนทนา");
    return;
  }

  try {
    const response = await fetch(
      `/conversations/${encodeURIComponent(selectedConversationId)}`,
      {
        method: "PATCH",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({title})
      }
    );

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    item.title = title;

    await loadConversations();
    await openConversation(selectedConversationId);

    alert("เปลี่ยนชื่อบทสนทนาสำเร็จ");

  } catch (error) {
    alert(`เปลี่ยนชื่อไม่สำเร็จ: ${error.message}`);
  }
}

async function deleteConversation() {
  if (!selectedConversationId) return;

  const item = inboxConversations.find(
    x => x.id === selectedConversationId
  );

  if (!item) return;

  const confirmed = confirm(
    `ต้องการลบบทสนทนา "${item.title}" ใช่หรือไม่?\n\nข้อความทั้งหมดในบทสนทนานี้จะถูกลบด้วย และไม่สามารถกู้คืนได้`
  );

  if (!confirmed) return;

  try {
    const response = await fetch(
      `/conversations/${encodeURIComponent(selectedConversationId)}`,
      {method: "DELETE"}
    );

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    selectedConversationId = null;

    document.getElementById("chat-header").innerHTML =
      `<div><div class="chat-header-title">เลือกบทสนทนา</div><div class="chat-header-meta">เลือกแชทเพื่ออ่านข้อความ</div></div>`;

    document.getElementById("chat-messages").innerHTML =
      `<div class="empty">ยังไม่ได้เลือกบทสนทนา</div>`;

    document.getElementById("message-input").value = "";

    document.getElementById("send-status").textContent =
      "ลบบทสนทนาแล้ว";

    await loadConversations();

    alert("ลบบทสนทนาสำเร็จ");

  } catch (error) {
    alert(`ลบบทสนทนาไม่สำเร็จ: ${error.message}`);
  }
}


async function toggleConversationPin() {
  if (!selectedConversationId) return;

  const item = inboxConversations.find(
    x => x.id === selectedConversationId
  );
  if (!item) return;

  const nextState = !Boolean(item.is_pinned);

  try {
    const response = await fetch(
      `/conversations/${encodeURIComponent(selectedConversationId)}/pin`,
      {
        method: "PATCH",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({is_pinned: nextState})
      }
    );

    if (!response.ok) throw new Error(`HTTP ${response.status}`);

    await loadConversations();
    await openConversation(selectedConversationId);

  } catch (error) {
    alert(`เปลี่ยนสถานะปักหมุดไม่สำเร็จ: ${error.message}`);
  }
}
