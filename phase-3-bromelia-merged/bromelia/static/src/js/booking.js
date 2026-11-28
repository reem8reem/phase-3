/** @odoo-module **/
document.addEventListener('DOMContentLoaded', () => {
    const checkIn = document.getElementById('bromelia_check_in');
    const checkOut = document.getElementById('bromelia_check_out');
    const totalEl = document.getElementById('bromelia_live_total');
    if (checkIn && checkOut && totalEl) {
        const rate = parseFloat(totalEl.dataset.rate || '0');
        const updateTotal = () => {
            if (checkIn.value && checkOut.value) {
                const d1 = new Date(checkIn.value);
                const d2 = new Date(checkOut.value);
                const nights = Math.max(Math.round((d2 - d1) / 86400000), 0);
                totalEl.textContent = (nights * rate).toFixed(2) + ' AED (' + nights + ' nights)';
            }
        };
        checkIn.addEventListener('change', updateTotal);
        checkOut.addEventListener('change', updateTotal);
        updateTotal();
    }
});
