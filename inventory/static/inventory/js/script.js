document.addEventListener('DOMContentLoaded', function () {
    console.log('StockMaster Inventory Loaded');

    // Add active class handling for sidebar (simple version)
    const currentPath = window.location.pathname;
    const navLinks = document.querySelectorAll('.sidebar-nav .nav-link');

    navLinks.forEach(link => {
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
        }
    });
});
