
(() => {
    const $ = (id) => document.getElementById(id);

    const form = $("aiForm");
    const input = $("aiInput");
    const sendButton = $("aiSend");
    const chat = $("aiChat");
    const cityLabel = $("aiCityName");

    if (!form || !input || !sendButton || !chat) return;

    let history = [];
    let activeCity = "";

    // Read weather data from the existing app.js state.
    function getWeatherContext() {
        if (typeof state === "undefined") return null;

        return state.weather || null;
    }

    // Display messages safely using textContent.
    function addMessage(role, content, extraClass = "") {
        const wrapper = document.createElement("div");

        wrapper.className =
            `ai-message ai-message-${role} ${extraClass}`.trim();

        if (role === "assistant") {
            const avatar = document.createElement("span");

            avatar.className = "ai-avatar";
            avatar.textContent = "✦";

            wrapper.appendChild(avatar);
        }

        const paragraph = document.createElement("p");
        paragraph.textContent = content;

        wrapper.appendChild(paragraph);
        chat.appendChild(wrapper);

        chat.scrollTop = chat.scrollHeight;

        return wrapper;
    }

    // Reset conversation when the selected city changes.
    function resetConversation(city) {
        history = [];
        chat.replaceChildren();

        addMessage(
            "assistant",
            `You're viewing ${city}. Ask me about its current weather or forecast.`
        );
    }

    // Synchronize the assistant with the dashboard.
    function syncCity() {
        const weather = getWeatherContext();

        if (!weather || !weather.location) return;

        const city = [
            weather.location.name,
            weather.location.country
        ].filter(Boolean).join(", ");

        cityLabel.textContent = city || "your location";

        if (city && city !== activeCity) {
            activeCity = city;
            resetConversation(city);
        }
    }

    // Send a question to the Flask backend.
    async function ask(question) {
        const cleanQuestion = question.trim();

        if (!cleanQuestion) return;

        const weather = getWeatherContext();

        if (!weather) {
            addMessage(
                "assistant",
                "Please load a city's weather data first."
            );
            return;
        }

        addMessage("user", cleanQuestion);

        input.value = "";
        sendButton.disabled = true;
        input.disabled = true;

        const typing = addMessage(
            "assistant",
            "Checking the weather details...",
            "ai-typing"
        );

        try {
            const response = await fetch("/api/assistant", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    message: cleanQuestion,
                    weather: weather,
                    history: history
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.error || "The assistant couldn't respond."
                );
            }

            if (
                typeof result.answer !== "string" ||
                !result.answer.trim()
            ) {
                throw new Error("The assistant returned an empty response.");
            }

            typing.remove();

            addMessage("assistant", result.answer);

            history.push(
                { role: "user", content: cleanQuestion },
                { role: "assistant", content: result.answer }
            );

            // Backend accepts only the latest 8 messages.
            history = history.slice(-8);

        } catch (error) {
            typing.remove();

            addMessage(
                "assistant",
                error.message || "Something went wrong. Please try again."
            );

        } finally {
            sendButton.disabled = false;
            input.disabled = false;
            input.focus();
        }
    }

    // Handle normal chat submission.
    form.addEventListener("submit", (event) => {
        event.preventDefault();
        ask(input.value);
    });

    // Handle suggested questions.
    document
        .querySelectorAll("#aiSuggestions [data-question]")
        .forEach((button) => {
            button.addEventListener("click", () => {
                ask(button.dataset.question || "");
            });
        });

    // Watch for city changes in the existing dashboard.
    const placeName = $("placeName");

    if (placeName) {
        new MutationObserver(syncCity).observe(placeName, {
            childList: true,
            characterData: true,
            subtree: true
        });
    }

    // Initial synchronization.
    syncCity();

})();


