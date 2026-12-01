// =========================
// Theme & Accent Color System
// =========================
(function () {
    var html = document.documentElement;
    var themeToggle = document.getElementById('themeToggle');
    var colorBtn = document.getElementById('colorBtn');
    var popover = document.getElementById('colorPopover');
    var swatches = document.querySelectorAll('#swatchGrid .swatch');

    // Accent definitions: each scheme defines primary colors for light and dark modes
    var accents = {
        blue:   { light: ['#003b71', '#00264a', '#0066a1'], dark: ['#4da3d1', '#3a8ab8', '#5db9e8'] },
        teal:   { light: ['#006d6f', '#005055', '#008a8c'], dark: ['#4db8b8', '#3a9e9e', '#5dc8c8'] },
        green:  { light: ['#1b6d30', '#145222', '#228b3a'], dark: ['#4dba6a', '#3a9e55', '#5dcc7a'] },
        purple: { light: ['#5c2d91', '#442070', '#7a3db8'], dark: ['#9a6dd7', '#8055c0', '#aa80e0'] },
        orange: { light: ['#c75100', '#9a3e00', '#e86000'], dark: ['#e08840', '#cc7030', '#f0a050'] },
        rose:   { light: ['#a3173b', '#7a0f2a', '#c41e4a'], dark: ['#d46070', '#c04858', '#e07080'] }
    };

    function getCurrentTheme() {
        return html.getAttribute('data-theme') || 'light';
    }

    function applyAccent(name) {
        var mode = getCurrentTheme();
        var colors = accents[name][mode];
        html.setAttribute('data-accent', name);
        html.style.setProperty('--primary', colors[0]);
        html.style.setProperty('--primary-dark', colors[1]);
        html.style.setProperty('--primary-light', colors[2]);
    }

    function setTheme(mode) {
        html.setAttribute('data-theme', mode);
        if (themeToggle) {
            themeToggle.innerHTML = mode === 'dark' ? '🌙' : '☀️';
        }
        // Re-apply current accent for the new mode
        var accent = html.getAttribute('data-accent') || 'blue';
        applyAccent(accent);
    }

    function updateSwatchActive(accent) {
        swatches.forEach(function (s) {
            s.classList.toggle('active', s.getAttribute('data-accent') === accent);
        });
    }

    // --- Init from localStorage ---
    var savedTheme = localStorage.getItem('theme');
    var savedAccent = localStorage.getItem('accent') || 'blue';

    if (savedTheme) setTheme(savedTheme);
    applyAccent(savedAccent);
    updateSwatchActive(savedAccent);

    // --- Theme toggle ---
    if (themeToggle) {
        themeToggle.addEventListener('click', function () {
            var next = getCurrentTheme() === 'dark' ? 'light' : 'dark';
            setTheme(next);
            localStorage.setItem('theme', next);
        });
    }

    // --- Color popover toggle ---
    if (colorBtn && popover) {
        colorBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            popover.classList.toggle('visible');
        });

        document.addEventListener('click', function (e) {
            if (!popover.contains(e.target) && e.target !== colorBtn) {
                popover.classList.remove('visible');
            }
        });
    }

    // --- Swatch clicks ---
    swatches.forEach(function (swatch) {
        swatch.addEventListener('click', function (e) {
            e.stopPropagation();
            var name = swatch.getAttribute('data-accent');
            applyAccent(name);
            updateSwatchActive(name);
            localStorage.setItem('accent', name);
            popover.classList.remove('visible');
        });
    });
})();

// =========================
// Desktop Pets
// =========================
(function () {
    var petBtn = document.getElementById('petBtn');
    var popover = document.getElementById('petPopover');
    var cat = document.getElementById('deskCat');
    var monkey = document.getElementById('deskMonkey');
    var optCat = document.getElementById('petOptCat');
    var optMonkey = document.getElementById('petOptMonkey');
    var catCheckbox = optCat ? optCat.querySelector('input') : null;
    var monkeyCheckbox = optMonkey ? optMonkey.querySelector('input') : null;

    function setPetVisible(pet, checkbox, visible) {
        pet.classList.toggle('hidden', !visible);
        if (checkbox) checkbox.checked = visible;
        localStorage.setItem('pet_' + pet.id, visible ? '1' : '0');
    }

    function loadPet(pet, checkbox) {
        var visible = localStorage.getItem('pet_' + pet.id) !== '0';
        setPetVisible(pet, checkbox, visible);
    }

    // Init
    if (cat && optCat) loadPet(cat, catCheckbox);
    if (monkey && optMonkey) loadPet(monkey, monkeyCheckbox);

    // Pet button → toggle popover
    if (petBtn && popover) {
        petBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            popover.classList.toggle('visible');
        });

        document.addEventListener('click', function (e) {
            if (!popover.contains(e.target) && e.target !== petBtn) {
                popover.classList.remove('visible');
            }
        });
    }

    // Toggle switches — rely on native label+checkbox behavior
    if (optCat && catCheckbox) {
        catCheckbox.addEventListener('change', function () {
            setPetVisible(cat, catCheckbox, catCheckbox.checked);
        });
    }

    if (optMonkey && monkeyCheckbox) {
        monkeyCheckbox.addEventListener('change', function () {
            setPetVisible(monkey, monkeyCheckbox, monkeyCheckbox.checked);
        });
    }

    // Cat click → bounce
    if (cat) {
        cat.addEventListener('click', function () {
            if (cat.classList.contains('bounce')) return;
            cat.style.animation = 'none';
            void cat.offsetHeight;
            cat.style.animation = 'catBounce 0.5s ease';
            cat.addEventListener('animationend', function handler() {
                cat.removeEventListener('animationend', handler);
                cat.style.animation = 'catWalk 14s linear infinite';
            });
        });
    }

    // Monkey click → flip
    if (monkey) {
        monkey.addEventListener('click', function () {
            if (monkey.classList.contains('flip')) return;
            monkey.classList.remove('idle');
            monkey.style.animation = 'none';
            void monkey.offsetHeight;
            monkey.style.animation = 'monkeyFlip 0.7s ease';
            monkey.addEventListener('animationend', function handler() {
                monkey.removeEventListener('animationend', handler);
                monkey.classList.add('idle');
                monkey.style.animation = 'monkeySwing 3s ease-in-out infinite';
            });
        });
    }
})();

// =========================
// Highlight current nav link
// =========================
(function () {
    var current = window.location.pathname;
    var links = document.querySelectorAll('.site-header nav a');
    links.forEach(function (link) {
        var href = link.getAttribute('href');
        if (href === current || (href !== '/' && current.startsWith(href))) {
            link.style.background = 'rgba(255,255,255,0.15)';
            link.style.color = '#fff';
        }
    });
})();
