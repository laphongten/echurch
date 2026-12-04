"use strict";
const token = window.location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(token)) {
    const input = document.getElementById("id_token");
    if (input) input.value = token;
}
if (window.location.hash) {
    window.history.replaceState(null, "", window.location.pathname);
}
