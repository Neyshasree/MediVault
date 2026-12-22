
document.addEventListener("DOMContentLoaded", function () {

    // Highlight the current page in the sidebar
    const currentPath = window.location.pathname;

    document.querySelectorAll(".nav-link").forEach(function (link) {
        const linkPath = new URL(link.href).pathname;

        if (linkPath === currentPath) {
            link.classList.add("active");
        }
    });

    // Automatically hide flash messages
    const flashMessages = document.querySelectorAll(".flash-message");

    flashMessages.forEach(function (message) {
        setTimeout(function () {
            message.style.transition = "opacity 0.5s ease";
            message.style.opacity = "0";

            setTimeout(function () {
                message.remove();
            }, 500);

        }, 4000);
    });

});
