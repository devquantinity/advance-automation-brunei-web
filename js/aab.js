/* Advance Automation - the site's own script (the template's scripts are untouched apart from the note at the top of
   site.schunk.ef3d838b12b5ed87.js).  Loaded on every page.

   Footer: the copyright year ("2011 - <year>") is the visitor's current year, so it moves on by itself at New Year
   (the page carries the year it was built in, for the moment before this runs).

   Home, "Our services": the six cards show their picture and open one by one while the page scrolls.  A card opens
   (picture fades out, plus turns into a minus - css/aab.css, .aab-open) once its middle has scrolled above a line on
   the screen.  In a row the line is a little higher for each next card, so a row opens left to right and then the next
   row follows; on a phone every card is its own row.  Scrolling back up closes them again in reverse order. */
(function () {
    var year = String(new Date().getFullYear());
    var spans = document.querySelectorAll('.aab-year');
    for (var i = 0; i < spans.length; i++) spans[i].textContent = year;
})();

(function () {
    var cards = Array.prototype.slice.call(document.querySelectorAll('.fda-solutions-v4-item'));
    if (!cards.length) return;

    var FIRST = 0.72; // first card of a row: its middle passes 72% of the screen height
    var STEP = 0.11; // each next card of the row: 11% of the screen height higher
    var waiting = false;

    function update() {
        waiting = false;
        var screen = window.innerHeight || document.documentElement.clientHeight;
        var rowTop = null;
        var column = 0;
        for (var i = 0; i < cards.length; i++) {
            var box = cards[i].getBoundingClientRect();
            if (rowTop === null || Math.abs(box.top - rowTop) > 2) {
                rowTop = box.top;
                column = 0;
            } else {
                column += 1;
            }
            var line = screen * (FIRST - STEP * column);
            cards[i].classList.toggle('aab-open', box.top + box.height / 2 < line);
        }
    }

    function later() {
        if (!waiting) {
            waiting = true;
            window.requestAnimationFrame(update);
        }
    }

    window.addEventListener('scroll', later, { passive: true });
    window.addEventListener('resize', later);
    window.addEventListener('load', later);
    // the cards slide into place when they come into view; check again while that happens without scrolling
    window.setInterval(later, 400);
    later();
})();

/* About, the dark band "We are the leader ...": its background picture is far down the page, so it is fetched when
   the band comes near the screen (css/aab.css shows the picture once the band carries .aab-seen). */
(function () {
    var bands = document.querySelectorAll('.fda-expertise-v2');
    if (!bands.length) return;

    if (!('IntersectionObserver' in window)) {
        for (var i = 0; i < bands.length; i++) bands[i].classList.add('aab-seen');
        return;
    }
    var watch = new IntersectionObserver(
        function (entries) {
            for (var i = 0; i < entries.length; i++) {
                if (entries[i].isIntersecting) {
                    entries[i].target.classList.add('aab-seen');
                    watch.unobserve(entries[i].target);
                }
            }
        },
        { rootMargin: '1000px 0px' }
    );
    for (var k = 0; k < bands.length; k++) watch.observe(bands[k]);
})();

/* Contact form: there is no server behind it yet, so the message is handed to the visitor's mail program, composed
   here (subject and text) for the address the form carries in data-aab-mail.  When the form gets a real handler
   (build_contact() in _build/pages.py), the form no longer carries that address and this does nothing. */
(function () {
    var form = document.querySelector('form[data-aab-mail]');
    if (!form) return;

    form.addEventListener('submit', function (event) {
        event.preventDefault();
        var fields = form.querySelectorAll('input[name], textarea[name]');
        var subject = '';
        var lines = [];
        for (var i = 0; i < fields.length; i++) {
            var field = fields[i];
            if (field.type === 'submit' || !field.value) continue;
            if (field.name === 'Subject') subject = field.value;
            else if (field.tagName === 'TEXTAREA') lines.push('', field.value);
            else lines.push(field.name + ': ' + field.value);
        }
        var mail = 'mailto:' + form.getAttribute('data-aab-mail');
        window.open(mail + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(lines.join('\r\n')), '_self');
    });
})();

/* Home, hero film: the page starts with the film's still picture (css/aab.css).  The film itself (1.8 MB) is fetched
   once the page has finished loading, and only on screens from 768px up - not on phones, not for visitors who ask
   their browser for less data or less motion. */
(function () {
    var film = document.querySelector('video[data-aab-src]');
    if (!film) return;

    var started = false;

    function start() {
        if (started) return;
        started = true;
        var net = navigator.connection || {};
        if (!window.matchMedia('(min-width: 768px)').matches) return;
        if (net.saveData || /(^|-)2g$/.test(net.effectiveType || '')) return;
        if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        film.src = film.getAttribute('data-aab-src');
        var playing = film.play();
        if (playing && playing.catch) playing.catch(function () {});
    }

    if (document.readyState === 'complete') window.setTimeout(start, 0);
    else window.addEventListener('load', function () { window.setTimeout(start, 0); });
})();
