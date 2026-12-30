

import { initializeApp } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-app.js";
import { getAuth } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";
import { getFirestore } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-firestore.js";

// Firebase configuration
const firebaseConfig = {
    apiKey: "AIzaSyDxkzMRq5iyIMFBhHxJTyyRY4-ZvSkl6gM",
    authDomain: "documind-ai-3797a.firebaseapp.com",
    projectId: "documind-ai-3797a",
    storageBucket: "documind-ai-3797a.firebasestorage.app",
    messagingSenderId: "414407345422",
    appId: "1:414407345422:web:9b3d726a097b99d17cc35f"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);

// Initialize Firebase Authentication
export const auth = getAuth(app);

// Initialize Firestore Database
export const db = getFirestore(app);
