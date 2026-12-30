
import { auth } from "./firebase.js";

import {
    onAuthStateChanged
} from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";

onAuthStateChanged(auth, function(user) {
    if (!user) {
        window.location.href = "login.html";
    }
});
