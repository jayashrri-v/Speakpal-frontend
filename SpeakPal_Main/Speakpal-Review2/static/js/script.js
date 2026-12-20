// SpeakPal - Master Helper & Interview Engine

// Universal Notification Toast
function showNotification(message, type = "success") {
    let notif = document.getElementById("speakpal-toast");
    if (!notif) {
        notif = document.createElement("div");
        notif.id = "speakpal-toast";
        Object.assign(notif.style, {
            position: "fixed",
            bottom: "28px",
            right: "28px",
            padding: "14px 22px",
            borderRadius: "10px",
            fontSize: "14px",
            fontWeight: "600",
            zIndex: "99999",
            transition: "all 0.3s ease",
            boxShadow: "0 8px 24px rgba(0,0,0,0.12)",
            opacity: "0",
            transform: "translateY(12px)"
        });
        document.body.appendChild(notif);
    }

    notif.style.background = type === "success" ? "#3F5F4A" : "#D9534F";
    notif.style.color = "#FFFFFF";
    notif.innerText = message;
    notif.style.opacity = "1";
    notif.style.transform = "translateY(0)";

    setTimeout(() => {
        notif.style.opacity = "0";
        notif.style.transform = "translateY(12px)";
    }, 2500);
}

// Global User Nav Avatar Initializer
async function initUniversalNavAvatar() {
    const avatarLink = document.getElementById("navUserAvatar") || document.querySelector(".avatar-link");
    const loginBtn = document.getElementById("navLoginBtn");

    if (!avatarLink && !loginBtn) return;

    try {
        const res = await fetch("/api/user-stats");
        const data = await res.json();

        if (data.name && data.name !== "Candidate" && data.name !== "User") {
            const initial = data.name.trim().charAt(0).toUpperCase();
            if (avatarLink) {
                avatarLink.innerText = initial;
                avatarLink.title = `${data.name} (View Profile)`;
                avatarLink.style.display = "inline-grid";
            }
            if (loginBtn) loginBtn.style.display = "none";
        } else {
            if (loginBtn) loginBtn.style.display = "inline-block";
            if (avatarLink) avatarLink.style.display = "none";
        }
    } catch (err) {
        // Fallback to initial if cached
        console.warn("Nav avatar setup fallback:", err);
    }
}

// Global Show/Hide Password Eye Toggle
document.addEventListener("DOMContentLoaded", () => {
    initUniversalNavAvatar();

    const pwFields = document.querySelectorAll('input[type="password"]');
    pwFields.forEach(input => {
        if (input.parentElement.querySelector('.pw-toggle-btn')) return;
        input.parentElement.style.position = "relative";

        const toggleBtn = document.createElement("span");
        toggleBtn.className = "pw-toggle-btn";
        toggleBtn.innerHTML = "👁️";
        Object.assign(toggleBtn.style, {
            position: "absolute",
            right: "14px",
            top: "50%",
            transform: "translateY(-50%)",
            cursor: "pointer",
            userSelect: "none",
            fontSize: "15px",
            opacity: "0.6"
        });

        toggleBtn.addEventListener("click", () => {
            if (input.type === "password") {
                input.type = "text";
                toggleBtn.innerHTML = "🙈";
            } else {
                input.type = "password";
                toggleBtn.innerHTML = "👁️️";
            }
        });

        input.parentElement.appendChild(toggleBtn);
    });
});