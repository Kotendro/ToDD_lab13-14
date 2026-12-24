/**
 * Добавление строки в набор форм Django (formset), например товара в чек.
 *
 * Новая строка копируется из шаблона пустой формы (<template data-formset-empty>),
 * в котором Django пишет __prefix__ вместо номера строки. Номер заменяется
 * на текущее количество форм, а счётчик TOTAL_FORMS увеличивается -
 * по нему Django понимает, сколько строк пришло с формой.
 */
(function () {
    document.querySelectorAll('[data-formset]').forEach(function (container) {
        const prefix = container.dataset.formset;
        const total = container.querySelector(`[name="${prefix}-TOTAL_FORMS"]`);
        const rows = container.querySelector('[data-formset-rows]');
        const template = container.querySelector('[data-formset-empty]');

        container.querySelector('[data-formset-add]').addEventListener('click', function () {
            const index = Number(total.value);
            rows.insertAdjacentHTML('beforeend', template.innerHTML.replaceAll('__prefix__', index));
            total.value = index + 1;
            rows.lastElementChild.querySelectorAll('[data-input]').forEach(function (input) {
                input.dispatchEvent(new Event('rules:bind', { bubbles: true }));
            });
        });
    });
})();
