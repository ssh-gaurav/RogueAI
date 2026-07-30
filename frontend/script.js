document.addEventListener('DOMContentLoaded', () => {
    const topicInput = document.getElementById('topic-input');
    const API_KEY = "myresearchapikey123"; // Matches .env FASTAPI_API_KEY
    const researchBtn = document.getElementById('research-btn');
    const loadingState = document.getElementById('loading-state');
    const loadingMessage = document.getElementById('loading-message');
    const errorMessage = document.getElementById('error-message');
    const resultContainer = document.getElementById('result-container');
    const resultTopic = document.getElementById('result-topic');
    const resultContent = document.getElementById('result-content');
    const downloadBtn = document.getElementById('download-btn');

    const loadingPhrases = ['Searching the web...', 'Reading documents...', 'Analyzing data...', 'Generating report...'];
    let phraseInterval;


    researchBtn.addEventListener('click', handleResearch);
    topicInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleResearch();
    });

    const isLocalhost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
    const API_BASE_URL = isLocalhost 
        ? 'http://127.0.0.1:8000' 
        : 'https://mulit-agent-researcher.onrender.com';

    async function handleResearch() {
        const topic = topicInput.value.trim();

        // Basic validation
        if (!topic) {
            showError("Please enter a topic to research.");
            return;
        }

        // Reset UI state
        hideError();
        hideResult();
        showLoading();
        researchBtn.disabled = true;

        try {
            // Fetch request to FastAPI backend
            const response = await fetch(`${API_BASE_URL}/api/research`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-API-Key': API_KEY
                },
                body: JSON.stringify({ topic: topic })
            });

            // Handle non-200 responses gracefully
            if (!response.ok) {
                if (response.status === 401 || response.status === 403) {
                    throw new Error("Authentication failed.");
                }
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `Server error: ${response.statusText}`);
            }

            const data = await response.json();

            // Validate backend response format (strict main.py format)
            if (data.status === 'success' && data.report) {
                showResult(data.topic || topic, data.report);
            } else {
                throw new Error("Unexpected response format from the server.");
            }

        } catch (error) {
            // Handle fetch errors (network down, cors, etc.)
            if (error.name === 'TypeError' && error.message.includes('fetch')) {
                showError("Our servers are currently unreachable. Please check your internet connection or try again later.");
            } else {
                showError(error.message);
            }
        } finally {
            hideLoading();
            researchBtn.disabled = false;
        }
    }

    // --- UI Helper Functions ---

    function showLoading() {
        loadingState.classList.remove('hidden');
        let phraseIndex = 0;
        loadingMessage.textContent = loadingPhrases[phraseIndex];

        // Animate loading message to show progress visually
        phraseInterval = setInterval(() => {
            phraseIndex = (phraseIndex + 1) % loadingPhrases.length;
            loadingMessage.textContent = loadingPhrases[phraseIndex];
        }, 2000);
    }

    function hideLoading() {
        loadingState.classList.add('hidden');
        clearInterval(phraseInterval);
    }

    function showError(message) {
        errorMessage.textContent = message;
        errorMessage.classList.remove('hidden');
    }

    function hideError() {
        errorMessage.classList.add('hidden');
    }

    function showResult(topic, content) {
        resultTopic.textContent = `Research: ${topic}`;
        resultContent.textContent = content; // Using textContent preserves line breaks via CSS white-space: pre-wrap
        resultContainer.classList.remove('hidden');
        downloadBtn.classList.remove('hidden');
        
        downloadBtn.onclick = async () => {
            const originalText = downloadBtn.textContent;
            downloadBtn.disabled = true;
            downloadBtn.textContent = 'Generating PDF...';
            try {
                const response = await fetch(`${API_BASE_URL}/api/download`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ topic: topic, report: content })
                });
                
                if (!response.ok) {
                    throw new Error("Failed to generate PDF");
                }
                
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.style.display = 'none';
                a.href = url;
                // Get filename from Content-Disposition header if possible
                let filename = `research_${topic.replace(/[^a-z0-9]/gi, '_').toLowerCase()}.pdf`;
                const disposition = response.headers.get('Content-Disposition');
                if (disposition && disposition.indexOf('filename=') !== -1) {
                    const matches = /filename="([^"]+)"/.exec(disposition);
                    if (matches != null && matches[1]) filename = matches[1];
                }
                a.download = filename;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                a.remove();
            } catch (error) {
                alert("Error downloading PDF: " + error.message);
            } finally {
                downloadBtn.disabled = false;
                downloadBtn.textContent = originalText;
            }
        };
    }

    function hideResult() {
        resultContainer.classList.add('hidden');
        downloadBtn.classList.add('hidden');
    }
});
