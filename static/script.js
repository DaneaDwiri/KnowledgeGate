document.addEventListener("DOMContentLoaded", function () {

    const loginSection = document.getElementById("login-section");
    const registerSection = document.getElementById("register-section");
    const welcomeSection = document.getElementById("welcome-section");

    const loginForm = document.getElementById("login-form");
    const registerForm = document.getElementById("register-form");

    const showRegister = document.getElementById("show-register");
    const showLogin = document.getElementById("show-login");

    const welcomeMessage = document.getElementById("welcome-message");
    const message = document.getElementById("message");
    const logoutBtn = document.getElementById("logout-btn");

    function showMessage(text, success = false) {
        message.textContent = text;
        message.style.color = success ? "green" : "red";
    }

    showRegister.addEventListener("click", function (e) {
        e.preventDefault();
        loginSection.classList.add("hidden");
        registerSection.classList.remove("hidden");
        showMessage("");
    });

    showLogin.addEventListener("click", function (e) {
        e.preventDefault();
        registerSection.classList.add("hidden");
        loginSection.classList.remove("hidden");
        showMessage("");
    });

    registerForm.addEventListener("submit", async function (e) {
        e.preventDefault();

        const name = document.getElementById("reg-name").value.trim();
        const email = document.getElementById("reg-email").value.trim();
        const password = document.getElementById("reg-password").value;
        const confirm = document.getElementById("reg-confirm").value;

        if (password !== confirm) {
            showMessage("Passwords do not match");
            return;
        }

        try {
            const response = await fetch("/register", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    name: name,
                    email: email,
                    password: password
                })
            });

            const data = await response.json();

            if (!response.ok) {
                showMessage(data.detail || "Registration failed");
                return;
            }

            registerSection.classList.add("hidden");
            welcomeSection.classList.remove("hidden");
            welcomeMessage.textContent = "Welcome, " + name + "!";

        } catch (error) {
            showMessage("Could not connect to server");
        }
    });

    loginForm.addEventListener("submit", async function (e) {
        e.preventDefault();

        const email = document.getElementById("login-email").value.trim();
        const password = document.getElementById("login-password").value;

        try {
            const response = await fetch("/login", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    email: email,
                    password: password
                })
            });

            const data = await response.json();

            if (!response.ok) {
                showMessage(data.detail || "Login failed");
                return;
            }

            loginSection.classList.add("hidden");
            registerSection.classList.add("hidden");
            welcomeSection.classList.remove("hidden");

            welcomeMessage.textContent = "Welcome!";

        } catch (error) {
            showMessage("Could not connect to server");
        }
    });

    logoutBtn.addEventListener("click", async function () {
        try {
            await fetch("/logout", {
                method: "POST"
            });

            welcomeSection.classList.add("hidden");
            loginSection.classList.remove("hidden");
            loginForm.reset();
            showMessage("You have logged out successfully", true);

        } catch (error) {
            showMessage("Logout failed");
        }
    });

});