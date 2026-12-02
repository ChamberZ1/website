/* Bike Purity Test. Scores in the browser; only the final score ever goes into the address. */
(function () {
    const form = document.getElementById('purity-form');
    const result = document.getElementById('purity-result');
    if (!form || !result) return;

    const byId = (id) => document.getElementById(id);
    const boxes = form.querySelectorAll('input[type="checkbox"]');
    const share = byId('purity-share');
    const retake = byId('purity-retake');
    const verdicts = [...byId('purity-verdicts').children]
        .map((item) => ({ min: Number(item.dataset.min), title: item.dataset.title, blurb: item.textContent }))
        .sort((a, b) => b.min - a.min);
    let score = 0;
    let resetLabel;

    function show(value, shared) {
        const verdict = verdicts.find(({ min }) => value >= min);
        score = value;
        byId('purity-result-heading').textContent = shared ? 'Shared score' : 'Your score';
        byId('purity-score').textContent = value;
        byId('purity-verdict').textContent = verdict.title;
        byId('purity-blurb').textContent = verdict.blurb;
        share.hidden = shared;
        retake.textContent = shared ? 'Take the test' : 'Retake';
        form.hidden = true;
        result.hidden = false;
        history.replaceState(null, '', '?score=' + value);
        result.focus();
    }

    form.addEventListener('submit', function (event) {
        event.preventDefault();
        show(boxes.length - form.querySelectorAll('input:checked').length, false);
    });

    retake.addEventListener('click', function () {
        form.reset();
        result.hidden = true;
        form.hidden = false;
        history.replaceState(null, '', location.pathname);
        boxes[0].focus();
    });

    byId('purity-print').addEventListener('click', function () {
        window.print();
    });

    share.addEventListener('click', async function () {
        const url = location.origin + location.pathname + '?score=' + score;
        // Phones get the share sheet; desktops copy the link.
        if (navigator.share && matchMedia('(pointer: coarse)').matches) {
            try {
                await navigator.share({ title: 'Bike Purity Test', text: 'I scored ' + score + ' on the Bike Purity Test.', url: url });
            } catch (error) {
                /* Closing the share sheet is not an error worth showing. */
            }
            return;
        }
        try {
            await navigator.clipboard.writeText(url);
            share.textContent = 'Link copied';
        } catch (error) {
            share.textContent = 'Copy it from the address bar';
        }
        clearTimeout(resetLabel);
        resetLabel = setTimeout(function () { share.textContent = 'Copy link'; }, 2500);
    });

    byId('purity-nojs').hidden = true;
    byId('purity-submit').hidden = false;
    if (matchMedia('(pointer: coarse)').matches && navigator.share) share.textContent = 'Share';

    const shared = new URLSearchParams(location.search).get('score');
    if (/^\d{1,3}$/.test(shared || '') && Number(shared) <= boxes.length) show(Number(shared), true);
})();
