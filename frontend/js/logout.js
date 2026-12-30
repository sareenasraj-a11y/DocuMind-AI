
import { auth } from "./firebase.js";

import {
    signOut
} from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";

const logoutButton = document.getElementById("logoutButton");

if (logoutButton) {
    logoutButton.addEventListener("click", async function() {
        try {
            await signOut(auth);

            alert("You have logged out successfully!");
            window.location.href = "login.html";

        } catch (error) {
            console.error("Logout error:", error);
            alert("Logout failed: " + error.message);
        }
    });
}
