
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const messages = document.getElementById("messages");
const typing = document.getElementById("typing");
const sendButton = document.getElementById("send-button");

const newChatButton = document.getElementById("new-chat-button");
const clearChatButton = document.getElementById("clear-chat-button");
const conversationList = document.getElementById("conversation-list");
const welcome = document.getElementById("welcome");

let isSending = false;
let selectedConversationId = null;


// ===============================
// API REQUEST
// ===============================

async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Request failed.");
    }

    return data;
}


// ===============================
// DISPLAY MESSAGE
// ===============================

function addMessage(text, role) {
    const bubble = document.createElement("div");

    bubble.classList.add("message", role);
    bubble.textContent = text;

    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;

    updateWelcome();
}


// ===============================
// WELCOME SCREEN
// ===============================

function updateWelcome() {
    if (welcome) {
        welcome.hidden = messages.children.length > 0;
    }
}


// ===============================
// SHOW CHAT HISTORY
// ===============================

function showHistory(history) {
    messages.replaceChildren();

    for (const item of history || []) {
        addMessage(
            item.content,
            item.role === "assistant" ? "bot" : "user"
        );
    }

    updateWelcome();
}


// ===============================
// CONTEXT MENU
// ===============================

const contextMenu = document.createElement("div");

contextMenu.className = "conversation-context-menu";
contextMenu.hidden = true;

const deleteOption = document.createElement("button");

deleteOption.type = "button";
deleteOption.textContent = "🗑 Delete conversation";

contextMenu.appendChild(deleteOption);
document.body.appendChild(contextMenu);


// Context menu CSS

const menuStyle = document.createElement("style");

menuStyle.textContent = `
.conversation-context-menu {
    position: fixed;
    z-index: 99999;
    min-width: 190px;
    padding: 5px;
    background: #222;
    border: 1px solid #444;
    border-radius: 8px;
    box-shadow: 0 5px 20px rgba(0,0,0,0.3);
}

.conversation-context-menu button {
    width: 100%;
    padding: 10px;
    border: none;
    border-radius: 5px;
    background: transparent;
    color: #ff6b6b;
    text-align: left;
    cursor: pointer;
}

.conversation-context-menu button:hover {
    background: #383838;
}
`;

document.head.appendChild(menuStyle);


// Close context menu

function closeContextMenu() {
    contextMenu.hidden = true;
    selectedConversationId = null;
}

document.addEventListener("click", closeContextMenu);

document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
        closeContextMenu();
    }
});


// Delete conversation action

deleteOption.addEventListener("click", async (event) => {
    event.stopPropagation();

    if (!selectedConversationId || isSending) return;

    const conversationId = selectedConversationId;

    closeContextMenu();

    const confirmed = confirm(
        "Permanently delete this conversation?"
    );

    if (!confirmed) return;

    try {
        await apiRequest(
            `/api/delete-chat/${encodeURIComponent(conversationId)}`,
            { method: "DELETE" }
        );

        await loadHistory();
        await loadConversations();

    } catch (error) {
        alert(error.message);
    }
});


// ===============================
// LOAD HISTORY
// ===============================

async function loadHistory() {
    try {
        const data = await apiRequest("/api/history");
        showHistory(data.history);

    } catch (error) {
        console.error("History loading failed:", error);
    }
}


// ===============================
// LOAD CONVERSATIONS
// ===============================

async function loadConversations() {
    if (!conversationList) return;

    try {
        const data = await apiRequest("/api/conversations");

        conversationList.replaceChildren();

        for (const conversation of data.conversations || []) {

            const item = document.createElement("div");
            item.className = "conversation-row";

            // Open conversation button

            const button = document.createElement("button");

            button.type = "button";
            button.className = "sidebar-item";
            button.textContent = conversation.title;
            button.title = conversation.title;

            if (conversation.id === data.active_id) {
                button.classList.add("active");
            }

            button.addEventListener("click", async () => {
                if (isSending) return;

                closeContextMenu();

                try {
                    await apiRequest(
                        `/api/conversations/${encodeURIComponent(conversation.id)}`,
                        { method: "POST" }
                    );

                    await loadHistory();
                    await loadConversations();

                } catch (error) {
                    alert(error.message);
                }
            });

            item.appendChild(button);


            // Right-click context menu

            item.addEventListener("contextmenu", (event) => {
                event.preventDefault();
                event.stopPropagation();

                if (isSending) return;

                selectedConversationId = conversation.id;

                const menuWidth = 200;
                const menuHeight = 55;

                contextMenu.style.left =
                    `${Math.max(5, Math.min(
                        event.clientX,
                        window.innerWidth - menuWidth - 5
                    ))}px`;

                contextMenu.style.top =
                    `${Math.max(5, Math.min(
                        event.clientY,
                        window.innerHeight - menuHeight - 5
                    ))}px`;

                contextMenu.hidden = false;
            });

            conversationList.appendChild(item);
        }

    } catch (error) {
        console.error("Conversation list failed:", error);
    }
}


// ===============================
// SEND MESSAGE
// ===============================

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (isSending) return;

    const message = input.value.trim();

    if (!message) return;

    isSending = true;

    input.disabled = true;
    sendButton.disabled = true;
    typing.hidden = false;

    addMessage(message, "user");

    input.value = "";

    try {
        const data = await apiRequest("/api/chat", {
            method: "POST",
            body: JSON.stringify({ message })
        });

        addMessage(data.reply, "bot");

        await loadConversations();

    } catch (error) {
        console.error("Chat error:", error);

        addMessage(
            error.message || "Something went wrong. Please try again.",
            "bot"
        );

    } finally {
        typing.hidden = true;

        input.disabled = false;
        sendButton.disabled = false;

        isSending = false;

        input.focus();
    }
});


// ===============================
// NEW CHAT
// ===============================

if (newChatButton) {
    newChatButton.addEventListener("click", async () => {
        if (isSending) return;

        try {
            await apiRequest("/api/new-chat", {
                method: "POST"
            });

            messages.replaceChildren();
            input.value = "";

            updateWelcome();

            await loadConversations();
            await loadHistory();

            input.focus();

        } catch (error) {
            alert(error.message);
        }
    });
}


// ===============================
// CLEAR CURRENT CHAT
// ===============================

if (clearChatButton) {
    clearChatButton.addEventListener("click", async () => {
        if (isSending) return;

        const confirmed = confirm(
            "Delete this conversation and all its messages?"
        );

        if (!confirmed) return;

        try {
            await apiRequest("/api/clear-chat", {
                method: "POST"
            });

            messages.replaceChildren();
            input.value = "";

            updateWelcome();

            await loadConversations();
            await loadHistory();

        } catch (error) {
            alert(error.message);
        }
    });
}


// ===============================
// SUGGESTION CARDS
// ===============================

document.querySelectorAll(".suggestion-card").forEach((card) => {
    card.addEventListener("click", () => {
        if (isSending) return;

        const question = card.dataset.question;

        if (!question) return;

        input.value = question;
        form.requestSubmit();
    });
});


// ===============================
// INITIALIZE CHATBOT
// ===============================

async function initializeChat() {
    await loadHistory();
    await loadConversations();
}

initializeChat();
