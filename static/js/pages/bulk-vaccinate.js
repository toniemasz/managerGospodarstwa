document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('bulk-vaccination-form');
    const toggleButton = document.querySelector('[data-toggle-vaccinations]');
    if (!form || !toggleButton) return;

    // form.elements includes checkboxes outside the form, across all groups.
    const checkboxes = Array.from(form.elements).filter((element) => (
        element.type === 'checkbox' && element.name === 'vaccination_selections'
    ));
    if (!checkboxes.length) return;

    const allChecked = () => checkboxes.every((checkbox) => checkbox.checked);
    const updateLabel = () => {
        toggleButton.textContent = allChecked() ? 'Odznacz wszystkie' : 'Zaznacz wszystkie';
    };

    toggleButton.addEventListener('click', () => {
        const shouldCheck = !allChecked();
        checkboxes.forEach((checkbox) => { checkbox.checked = shouldCheck; });
        updateLabel();
    });
    checkboxes.forEach((checkbox) => checkbox.addEventListener('change', updateLabel));
    window.addEventListener('pageshow', updateLabel);

    updateLabel();
    toggleButton.hidden = false;
});
