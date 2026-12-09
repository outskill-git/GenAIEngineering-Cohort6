
// ==========================================
// 1. DOM ELEMENTS
// ==========================================

const chatForm = document.getElementById("chatForm");

const messageInput = document.getElementById("messageInput");

const chatMessages = document.getElementById("chatMessages");

const chatContainer = document.getElementById("chatContainer");

const welcomeSection = document.getElementById("welcomeSection");

const sendButton = document.getElementById("sendButton");

const newChatButton = document.getElementById("newChatButton");

const csrfToken = document.querySelector(
    'meta[name="csrf-token"]'
).content;


// ==========================================
// 2. CONVERSATION STATE
// ==========================================

let conversationId = null;

let pendingConfirmationId = null;

let isProcessing = false;


// ==========================================
// 3. SCROLL TO LATEST MESSAGE
// ==========================================

function scrollToBottom() {

    chatContainer.scrollTop = chatContainer.scrollHeight;

}


// ==========================================
// 4. ADD MESSAGE TO CHAT
// ==========================================

function addMessage(role, text) {

    welcomeSection.style.display = "none";

    const message = document.createElement("div");

    message.className = `chat-message ${role}`;


    // Message avatar

    const avatar = document.createElement("div");

    avatar.className = "message-avatar";

    avatar.textContent = role === "user" ? "U" : "AI";


    // Message body

    const body = document.createElement("div");

    body.className = "message-body";


    // Sender name

    const name = document.createElement("div");

    name.className = "message-name";

    name.textContent = role === "user"
        ? "You"
        : "AI Assistant";


    // Message content

    const content = document.createElement("div");

    content.className = "message-content";

    // textContent prevents HTML and script injection.

    content.textContent = text;


    // Assemble message

    body.appendChild(name);

    body.appendChild(content);

    message.appendChild(avatar);

    message.appendChild(body);

    chatMessages.appendChild(message);

    scrollToBottom();

    return body;

}


// ==========================================
// 5. LOADING INDICATOR
// ==========================================

function showLoading() {

    const loading = addMessage(
        "assistant",
        "Thinking..."
    );

    loading.parentElement.id = "loadingMessage";

}


function hideLoading() {

    const loading = document.getElementById(
        "loadingMessage"
    );

    if (loading) {

        loading.remove();

    }

}


// ==========================================
// 6. PROCESSING STATE
// ==========================================

function setProcessing(status) {

    isProcessing = status;

    sendButton.disabled = status;

    messageInput.disabled = status;

    newChatButton.disabled = status;

    sendButton.textContent = status
        ? "Wait..."
        : "Send";


    document.querySelectorAll(
        ".confirm-button, .cancel-button, .suggestion-card"
    ).forEach(button => {

        button.disabled = status;

    });

}


// ==========================================
// 7. REMOVE CONFIRMATION BUTTONS
// ==========================================

function clearConfirmationButtons() {

    document.querySelectorAll(
        ".confirmation-actions"
    ).forEach(element => {

        element.remove();

    });

}


// ==========================================
// 8. CONFIRMATION BUTTONS
// ==========================================

function showConfirmationButtons(
    container,
    confirmationId
) {

    const actions = document.createElement("div");

    actions.className = "confirmation-actions";


    // Confirm button

    const confirmButton = document.createElement("button");

    confirmButton.type = "button";

    confirmButton.className = "confirm-button";

    confirmButton.textContent = "Confirm";

    confirmButton.disabled = isProcessing;


    // Cancel button

    const cancelButton = document.createElement("button");

    cancelButton.type = "button";

    cancelButton.className = "cancel-button";

    cancelButton.textContent = "Cancel";

    cancelButton.disabled = isProcessing;


    // Confirm operation

    confirmButton.addEventListener("click", () => {

        if (
            isProcessing ||
            pendingConfirmationId !== confirmationId
        ) {

            return;

        }

        sendMessage("Confirm", {

            id: confirmationId,

            decision: "confirm"

        });

    });


    // Cancel operation

    cancelButton.addEventListener("click", () => {

        if (
            isProcessing ||
            pendingConfirmationId !== confirmationId
        ) {

            return;

        }

        sendMessage("Cancel", {

            id: confirmationId,

            decision: "cancel"

        });

    });


    actions.appendChild(confirmButton);

    actions.appendChild(cancelButton);

    container.appendChild(actions);

    scrollToBottom();

}


// ==========================================
// 9. SEND MESSAGE TO FLASK BACKEND
// ==========================================

async function sendMessage(
    customMessage = null,
    confirmation = null
) {

    if (isProcessing) {

        return;

    }


    const message = (
        customMessage ?? messageInput.value
    ).trim();


    if (!message || message.length > 4000) {

        return;

    }


    // Handle typed confirmation commands

    if (pendingConfirmationId && !confirmation) {

        const decision = message.toLowerCase();

        if (
            decision === "confirm" ||
            decision === "cancel"
        ) {

            confirmation = {

                id: pendingConfirmationId,

                decision: decision

            };

        }

    }


    // Display user message

    addMessage("user", message);

    messageInput.value = "";

    messageInput.style.height = "auto";

    setProcessing(true);

    showLoading();


    try {

        // Call Flask chat endpoint

        const response = await fetch("/api/chat", {

            method: "POST",

            credentials: "same-origin",

            headers: {

                "Content-Type": "application/json",

                "X-CSRFToken": csrfToken

            },

            body: JSON.stringify({

                message: message,

                conversation_id: conversationId,

                confirmation: confirmation

            })

        });


        // Handle expired authentication

        if (
            response.status === 401 ||
            response.redirected
        ) {

            window.location.href = "/login";

            return;

        }


        // Validate response format

        const contentType =
            response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {

            throw new Error(
                "Invalid response from server."
            );

        }


        const data = await response.json();

        hideLoading();


        // Handle backend errors

        if (!response.ok || data.success === false) {

            addMessage(

                "assistant",

                data.response ||
                "Unable to process your request."

            );

            return;

        }


        // Preserve conversation ID

        if (data.conversation_id) {

            conversationId = data.conversation_id;

        }


        // Remove previous confirmation controls

        clearConfirmationButtons();


        // Display AI Assistant response

        const assistantMessage = addMessage(

            "assistant",

            data.response || "No response received."

        );


        // Check whether confirmation is required

        if (
            data.requires_confirmation &&
            data.confirmation_id
        ) {

            pendingConfirmationId = data.confirmation_id;

            showConfirmationButtons(

                assistantMessage,

                pendingConfirmationId

            );

        } else {

            pendingConfirmationId = null;

        }

    } catch (error) {

        hideLoading();

        console.error("Chat API Error:", error);


        // A failed connection does not prove that
        // a database operation failed.

        if (confirmation?.decision === "confirm") {

            clearConfirmationButtons();

            pendingConfirmationId = null;

            addMessage(

                "assistant",

                "The operation result could not be verified. " +
                "Please check your request status before " +
                "attempting the operation again."

            );

        } else {

            addMessage(

                "assistant",

                "Unable to communicate with AI Assistant. " +
                "Please check your connection and try again."

            );

        }

    } finally {

        hideLoading();

        setProcessing(false);

        messageInput.focus();

        scrollToBottom();

    }

}


// ==========================================
// 10. HANDLE CHAT FORM SUBMISSION
// ==========================================

chatForm.addEventListener("submit", event => {

    event.preventDefault();

    sendMessage();

});


// ==========================================
// 11. ENTER KEY SUPPORT
// ==========================================

messageInput.addEventListener("keydown", event => {

    // Enter sends the message.
    // Shift + Enter creates a new line.

    if (
        event.key === "Enter" &&
        !event.shiftKey &&
        !event.isComposing
    ) {

        event.preventDefault();

        sendMessage();

    }

});


// ==========================================
// 12. AUTO-RESIZE MESSAGE INPUT
// ==========================================

messageInput.addEventListener("input", () => {

    messageInput.style.height = "auto";

    messageInput.style.height = Math.min(

        messageInput.scrollHeight,

        160

    ) + "px";

});


// ==========================================
// 13. ROLE-BASED SUGGESTED PROMPTS
// ==========================================

document.querySelectorAll(
    ".suggestion-card"
).forEach(button => {

    button.addEventListener("click", () => {

        if (isProcessing) {

            return;

        }

        const prompt = button.dataset.prompt;

        if (prompt) {

            sendMessage(prompt);

        }

    });

});


// ==========================================
// 14. START NEW CONVERSATION
// ==========================================

newChatButton.addEventListener("click", async () => {

    if (isProcessing) {

        return;

    }


    // Cancel an existing pending operation
    // before resetting the conversation.

    if (pendingConfirmationId) {

        const proceed = window.confirm(

            "An operation is waiting for confirmation. " +
            "Cancel it and start a new conversation?"

        );

        if (!proceed) {

            return;

        }

        await sendMessage("Cancel", {

            id: pendingConfirmationId,

            decision: "cancel"

        });


        // Do not reset if cancellation is unverified.

        if (pendingConfirmationId) {

            return;

        }

    }


    // Reset frontend conversation state

    conversationId = null;

    pendingConfirmationId = null;

    chatMessages.replaceChildren();

    welcomeSection.style.display = "block";

    messageInput.value = "";

    messageInput.style.height = "auto";

    chatContainer.scrollTop = 0;

    messageInput.focus();

});


// ==========================================
// 15. INITIALIZE CHATBOT
// ==========================================

messageInput.focus();

console.log("AI Assistant initialized successfully.");
