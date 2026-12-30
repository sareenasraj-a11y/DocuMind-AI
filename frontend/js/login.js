
import { auth } from "./firebase.js";

import {
    signInWithEmailAndPassword
} from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";
import { sendPasswordResetEmail } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";

const loginForm = document.getElementById("loginForm");

if (loginForm) {
    loginForm.addEventListener("submit", async function(event) {
        event.preventDefault();

        const email = document.getElementById("email").value.trim();
        const password = document.getElementById("password").value;

        try {
            await signInWithEmailAndPassword(auth, email, password);

            alert("Login successful!");
            window.location.href = "dashboard.html";

        } catch (error) {
            console.error("Login error:", error);
            alert("Login failed: " + error.message);
        }
    });
}
const forgotPasswordLink = document.getElementById("forgotPasswordLink");

forgotPasswordLink.addEventListener("click", async function (event) {
    event.preventDefault();

    const email = document.getElementById("email").value;

    if (!email) {
        alert("Please enter your registered email address.");
        return;
    }

    try {
        await sendPasswordResetEmail(auth, email);

        alert("Password reset email sent! Please check your inbox.");
    } catch (error) {
        alert("Error: " + error.message);
    }
});

