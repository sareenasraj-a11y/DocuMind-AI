
// ======================================
// 1. WELCOME MESSAGE
// ======================================

console.log("Welcome to DocuMind AI!");


// ======================================
// 2. NAVBAR SCROLL EFFECT
// ======================================

const navbar = document.querySelector(".navbar");

if (navbar) {

    window.addEventListener("scroll", function () {

        if (window.scrollY > 30) {
            navbar.style.boxShadow = "0 4px 20px rgba(0,0,0,0.08)";
        } else {
            navbar.style.boxShadow = "none";
        }

    });

}

// ======================================
// 3. SCROLL REVEAL ANIMATIONS
// ======================================

const animatedElements = document.querySelectorAll(
    ".hero-content, .hero-visual, .feature-card, .about-content"
);

animatedElements.forEach(function (element) {
    element.style.opacity = "0";
    element.style.transform = "translateY(25px)";
    element.style.transition = "all 0.7s ease";
});

const observer = new IntersectionObserver(function (entries) {

    entries.forEach(function (entry) {

        if (entry.isIntersecting) {

            entry.target.style.opacity = "1";
            entry.target.style.transform = "translateY(0)";

            observer.unobserve(entry.target);
        }

    });

}, {
    threshold: 0.15
});

animatedElements.forEach(function (element) {
    observer.observe(element);
});


// ======================================
// 4. GET STARTED BUTTON MESSAGE
// ======================================

const startButtons = document.querySelectorAll(
    ".primary-btn, .signup-btn"
);

startButtons.forEach(function (button) {

    button.addEventListener("click", function (event) {

        if (button.getAttribute("href") === "register.html") {
            console.log("Opening DocuMind AI registration page.");
        }

    });

});


// ======================================
// 5. DYNAMIC FOOTER YEAR
// ======================================

const footer = document.querySelector(".footer");

if (footer) {

    const footerParagraph = footer.querySelector("p");

    if (footerParagraph) {
        footerParagraph.textContent =
            "© " + new Date().getFullYear() +
            " DocuMind AI. All rights reserved.";
    }

}


// DOCUMENT UPLOAD FUNCTIONALITY


const documentInput = document.getElementById("documentInput");
const dropArea = document.getElementById("dropArea");
const fileList = document.getElementById("fileList");
const processBtn = document.getElementById("processBtn");
const uploadMessage = document.getElementById("uploadMessage");
const documentPreview = document.getElementById("documentPreview");
const previewFilename = document.getElementById("previewFilename");
const previewCharacterCount = document.getElementById("previewCharacterCount");
const extractedText = document.getElementById("extractedText");

if (documentInput && dropArea && fileList && processBtn) {

    let selectedFiles = [];

    function displayFiles() {
        fileList.innerHTML = "";

        if (selectedFiles.length === 0) {
            fileList.innerHTML =
                '<p class="empty-files">No documents selected yet.</p>';
            return;
        }

        selectedFiles.forEach(function(file) {
            const item = document.createElement("div");
            item.className = "file-item";

            const name = document.createElement("span");
            name.textContent = "📄 " + file.name;

            const size = document.createElement("span");
            size.className = "file-size";
            size.textContent = (file.size / 1024).toFixed(2) + " KB";

            item.appendChild(name);
            item.appendChild(size);
            fileList.appendChild(item);
        });
    }

    function addFiles(files) {
        const allowedTypes = [".pdf", ".docx"];

        Array.from(files).forEach(function(file) {
            const extension = "." + file.name.split(".").pop().toLowerCase();

            if (!allowedTypes.includes(extension)) {
                alert(file.name + " is not supported. Please select PDF or DOCX.");
                return;
            }

            if (file.size > 10 * 1024 * 1024) {
                alert(file.name + " exceeds the 10 MB file limit.");
                return;
            }

            const alreadyExists = selectedFiles.some(function(existingFile) {
                return existingFile.name === file.name &&
                       existingFile.size === file.size;
            });

            if (!alreadyExists) {
                selectedFiles.push(file);
            }
        });

        displayFiles();

        if (uploadMessage) {
            uploadMessage.textContent =
                selectedFiles.length + " document(s) ready to upload.";
        }
    }

    documentInput.addEventListener("change", function() {
        addFiles(documentInput.files);
        documentInput.value = "";
    });

    dropArea.addEventListener("dragover", function(event) {
        event.preventDefault();
        dropArea.classList.add("drag-over");
    });

    dropArea.addEventListener("dragleave", function() {
        dropArea.classList.remove("drag-over");
    });

    dropArea.addEventListener("drop", function(event) {
        event.preventDefault();
        dropArea.classList.remove("drag-over");
        addFiles(event.dataTransfer.files);
    });

    
processBtn.addEventListener("click", async function() {
    console.log("UPLOAD BUTTON CLICKED");

    if (selectedFiles.length === 0) {
        uploadMessage.textContent = "Please select at least one document.";
        return;
    }

    processBtn.disabled = true;

    let successCount = 0;
    let failedFiles = [];

    uploadMessage.textContent = "Uploading documents to DocuMind AI...";

    for (const file of selectedFiles) {

        const formData = new FormData();
        formData.append("file", file);

        try {

            // Upload document
            const response = await fetch(
                " https://documind-ai-o0cy.onrender.com/api/upload",
                {
                    method: "POST",
                    body: formData
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Upload failed.");
            }

            console.log("Uploaded successfully:", result);

            // Extract document text
            const extractionResponse = await fetch(
                " https://documind-ai-o0cy.onrender.com/api/extract/" +
                encodeURIComponent(result.saved_filename)
            );

            const extractionResult = await extractionResponse.json();

            if (!extractionResponse.ok) {
                throw new Error(
                    extractionResult.detail || "Text extraction failed."
                );
            }

            

            // Display preview
            if (
                documentPreview &&
                previewFilename &&
                previewCharacterCount &&
                extractedText
            ) {

                previewFilename.textContent = file.name;

                previewCharacterCount.textContent =
                    extractionResult.character_count + " characters";

                extractedText.textContent = extractionResult.text;

                documentPreview.hidden = false;
                documentPreview.removeAttribute("hidden");
                documentPreview.style.display = "block";

                console.log("Document preview displayed successfully.");

            } else {
                console.error("One or more preview HTML elements are missing.");
            }

            successCount++;

            
            

            

        } catch (error) {

            console.error("Document processing error:", file.name, error);

            failedFiles.push(file.name);
        }
    }

    processBtn.disabled = false;

    if (failedFiles.length === 0) {

        uploadMessage.textContent =
            "Successfully uploaded " + successCount +
            " document(s) to DocuMind AI!";

        selectedFiles = [];
displayFiles();

console.log("Preview hidden status after clearing files:", documentPreview.hidden);

    } else {

        uploadMessage.textContent =
            successCount + " uploaded successfully. " +
            failedFiles.length + " failed. Please try again.";

        alert("Failed uploads:\n" + failedFiles.join("\n"));
    }

});

}


 // DOCUMIND AI - REAL DOCUMENT CHAT

const chatInput = document.getElementById("chatInput");
const sendMessage = document.getElementById("sendMessage");
const chatMessages = document.getElementById("chatMessages");
const clearChat = document.getElementById("clearChat");
const selectedDocument = document.getElementById("selectedDocument");
const documentSelectionMessage = document.getElementById("documentSelectionMessage");

if (chatInput && sendMessage && chatMessages && selectedDocument) {

    const welcomeMessage = `
        <div class="message ai-message">
            <div class="message-avatar">D</div>
            <div class="message-content">
                <strong>DocuMind AI</strong>
                <p>
                    Hello! I'm your document intelligence assistant.
                    Select an uploaded document and ask me questions
                    about its content.
                </p>
            </div>
        </div>
    `;

    
    // Load uploaded documents into dropdown
    async function loadDocuments() {

        selectedDocument.innerHTML =
            '<option value="">Loading documents...</option>';

        try {

            const response = await fetch(
                " https://documind-ai-o0cy.onrender.com/api/documents"
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Could not load documents.");
            }

            selectedDocument.innerHTML =
                '<option value="">-- Select a document --</option>';

            if (result.documents.length === 0) {

                selectedDocument.innerHTML =
                    '<option value="">No uploaded documents found</option>';

                documentSelectionMessage.textContent =
                    "Please upload a PDF or DOCX document first.";

                return;
            }

            result.documents.forEach(function(file) {

                const option = window.document.createElement("option");

                option.value = file.filename;
                option.textContent = file.display_name;
                selectedDocument.appendChild(option);

            });

            documentSelectionMessage.textContent =
                result.documents.length + " document(s) available.";

        } catch (error) {

            selectedDocument.innerHTML =
                '<option value="">Unable to load documents</option>';

            documentSelectionMessage.textContent =
                error.message;

            console.error("Document loading error:", error);
        }
    }

    // Add messages to conversation
    function addMessage(message, sender) {

        const messageDiv = document.createElement("div");

        messageDiv.className = "message " + sender + "-message";

        const content = document.createElement("div");
        content.className = "message-content";

        const heading = document.createElement("strong");

        heading.textContent =
            sender === "user" ? "You" : "DocuMind AI";

        const paragraph = document.createElement("p");

        paragraph.textContent = message;

        content.appendChild(heading);
        content.appendChild(paragraph);

        if (sender === "ai") {

            const avatar = document.createElement("div");

            avatar.className = "message-avatar";
            avatar.textContent = "D";

            messageDiv.appendChild(avatar);
        }

        messageDiv.appendChild(content);

        chatMessages.appendChild(messageDiv);

        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // Ask Gemini about selected document
    async function handleSendMessage() {

        const question = chatInput.value.trim();
        const filename = selectedDocument.value;

        if (question === "") {
            return;
        }

        if (filename === "") {

            addMessage(
                "Please select an uploaded document before asking a question.",
                "ai"
            );

            return;
        }

        addMessage(question, "user");

        chatInput.value = "";

        sendMessage.disabled = true;
        sendMessage.textContent = "Thinking...";

       


try {

    // Detect requests that should use the autonomous AI Agent
    const isAgentTask = /\b(summarize|summary|analy[sz]e|analysis|generate\s+(?:\d+\s+)?questions|create\s+(?:\d+\s+)?questions|multi[- ]step)\b/i.test(question);

    if (isAgentTask) {

        // Run the autonomous AI Agent
        const response = await fetch(
            " https://documind-ai-o0cy.onrender.com/api/agent/run",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    filename: filename,
                    task: question,
                    multi_step: true
                })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || "AI Agent task failed."
            );
        }

        // Display each completed agent task
        if (result.results && result.results.length > 0) {

            result.results.forEach(function(item) {

                addMessage(
                    "AI Agent - " + item.task_type.replace(/_/g, " ").toUpperCase() +
                    "\n\n" + item.result,
                    "ai"
                );

            });

        } else {

            addMessage(
                "The AI Agent completed the request but returned no results.",
                "ai"
            );

        }

    } else {

        // Normal document chat with conversation memory
        const memoryKey = "documindAgentSession_" + filename;

        let sessionId = sessionStorage.getItem(memoryKey);

        if (!sessionId) {
            sessionId = crypto.randomUUID();
            sessionStorage.setItem(memoryKey, sessionId);
        }

        const response = await fetch(
            " https://documind-ai-o0cy.onrender.com/api/agent/chat",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    filename: filename,
                    question: question,
                    session_id: sessionId
                })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || "AI request failed."
            );
        }

        addMessage(result.answer, "ai");
    }

} catch (error) {

    addMessage(
        "Sorry, I couldn't process your request. " + error.message,
        "ai"
    );

    console.error("DocuMind AI error:", error);

} finally {

    sendMessage.disabled = false;
    sendMessage.innerHTML = 'Send <span>➤</span>';
}
    }

    // Send button
    sendMessage.addEventListener("click", handleSendMessage);

    // Enter to send, Shift + Enter for new line
    chatInput.addEventListener("keydown", function(event) {

        if (event.key === "Enter" && !event.shiftKey) {

            event.preventDefault();

            handleSendMessage();
        }
    });

    // Suggested prompts
    document.querySelectorAll(".suggestion-btn").forEach(function(button) {

        button.addEventListener("click", function() {

            chatInput.value = button.dataset.question;

            handleSendMessage();
        });
    });

    // Clear conversation
    if (clearChat) {

        clearChat.addEventListener("click", function() {

            chatMessages.innerHTML = welcomeMessage;

        });
    }

    // Load documents when chat page opens
    loadDocuments();
}

// ======================================
// DOCUMIND AI BACKEND CONNECTION
// ======================================

async function testBackendConnection() {
    try {
        const response = await fetch(
            " https://documind-ai-o0cy.onrender.com/api/connection"
        );

        const data = await response.json();

        console.log("Backend Connection:", data.message);

    } catch (error) {
        console.error("Backend Connection Failed:", error);
    }
}


