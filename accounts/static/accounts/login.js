"use strict";
const field = document.getElementById("id_password");
const toggle = document.getElementById("password-visibility");
if (field && toggle) {
    toggle.hidden = false;
    const conceal = () => {
        field.type = "password";
        toggle.textContent = "Hiện mật khẩu";
        toggle.setAttribute("aria-pressed", "false");
    };
    toggle.addEventListener("click", () => {
        if (field.type === "password") {
            field.type = "text";
            toggle.textContent = "Ẩn mật khẩu";
            toggle.setAttribute("aria-pressed", "true");
        } else {
            conceal();
        }
    });
    field.form.addEventListener("submit", conceal);
    window.addEventListener("pagehide", conceal);
}
