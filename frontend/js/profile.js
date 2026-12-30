
import { auth, db } from "./firebase.js";

import {
    onAuthStateChanged,
    updateProfile,
    EmailAuthProvider,
    reauthenticateWithCredential,
    updatePassword
} from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";
import {
    doc,
    getDoc,
    setDoc
} from "https://www.gstatic.com/firebasejs/13.5.1/firebase-firestore.js";

const fullNameInput = document.getElementById("fullName");
const emailInput = document.getElementById("email");
const occupationInput = document.getElementById("occupation");
const profileForm = document.getElementById("profileForm");

onAuthStateChanged(auth, async function(user) {
    if (user) {
        emailInput.value = user.email || "";

        try {
            const userDoc = await getDoc(doc(db, "users", user.uid));

            if (userDoc.exists()) {
                const userData = userDoc.data();
                fullNameInput.value = userData.fullName || user.displayName || "";
                occupationInput.value = userData.occupation || "";
            } else {
                fullNameInput.value = user.displayName || "";
            }
        } catch (error) {
            console.error("Error loading profile:", error);
        }
    }
});

if (profileForm) {
    profileForm.addEventListener("submit", async function(event) {
        event.preventDefault();

        const user = auth.currentUser;

        if (!user) {
            alert("Please log in first.");
            return;
        }

        const fullName = fullNameInput.value.trim();
        const occupation = occupationInput.value.trim();

        try {
            await updateProfile(user, {
                displayName: fullName
            });

            await setDoc(doc(db, "users", user.uid), {
                fullName: fullName,
                email: user.email,
                occupation: occupation
            }, { merge: true });

            alert("Profile updated successfully!");

        } catch (error) {
            console.error("Profile update error:", error);
            alert("Failed to update profile: " + error.message);
        }
    });
}
// SAVE AND LOAD USER PREFERENCES

const emailNotifications = document.getElementById("emailNotifications");
const taskNotifications = document.getElementById("taskNotifications");
const themePreference = document.getElementById("themePreference");
const savePreferencesButton = document.getElementById("savePreferences");

// Load saved preferences
onAuthStateChanged(auth, async function(user) {
    if (user) {
        try {
            const userDoc = await getDoc(doc(db, "users", user.uid));

            if (userDoc.exists()) {
                const data = userDoc.data();
                const preferences = data.preferences || {};

                emailNotifications.checked =
                    preferences.emailNotifications ?? true;

                taskNotifications.checked =
                    preferences.taskNotifications ?? true;

                themePreference.value =
                    preferences.themePreference || "light";
            }
        } catch (error) {
            console.error("Error loading preferences:", error);
        }
    }
});

// Save preferences
if (savePreferencesButton) {
    savePreferencesButton.addEventListener("click", async function() {
        const user = auth.currentUser;

        if (!user) {
            alert("Please log in first.");
            return;
        }

        try {
            await setDoc(doc(db, "users", user.uid), {
                preferences: {
                    emailNotifications: emailNotifications.checked,
                    taskNotifications: taskNotifications.checked,
                    themePreference: themePreference.value
                }
            }, { merge: true });

            alert("Preferences saved successfully!");

        } catch (error) {
            console.error("Preferences save error:", error);
            alert("Failed to save preferences: " + error.message);
        }
    });
}
// UPDATE PASSWORD USING FIREBASE AUTHENTICATION

const passwordForm = document.getElementById("passwordForm");

if (passwordForm) {
    passwordForm.addEventListener("submit", async function(event) {
        event.preventDefault();

        const user = auth.currentUser;

        const currentPassword =
            document.getElementById("currentPassword").value;

        const newPassword =
            document.getElementById("newPassword").value;

        const confirmPassword =
            document.getElementById("confirmPassword").value;

        if (!user) {
            alert("Please log in first.");
            return;
        }

        if (newPassword.length < 8) {
            alert("New password must contain at least 8 characters.");
            return;
        }

        if (newPassword !== confirmPassword) {
            alert("New passwords do not match.");
            return;
        }

        try {
            const credential = EmailAuthProvider.credential(
                user.email,
                currentPassword
            );

            await reauthenticateWithCredential(user, credential);

            await updatePassword(user, newPassword);

            alert("Password updated successfully!");

            passwordForm.reset();

        } catch (error) {
            console.error("Password update error:", error);

            if (error.code === "auth/invalid-credential" ||
                error.code === "auth/wrong-password") {
                alert("Current password is incorrect.");
            } else {
                alert("Password update failed: " + error.message);
            }
        }
    });
}
