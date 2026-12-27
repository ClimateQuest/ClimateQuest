/*
 * Multi-language content wizard (see core/content_wizard.py and templates/content_wizard/wizard.html).
 *
 * All steps live in one form; this script shows one step at a time. Without JavaScript the form is one long page.
 * Language steps are only shown for the languages ticked in step 1. "Next" checks the visible step before moving on;
 * the server still validates everything and re-opens the first step with an error.
 */
(function () {
    'use strict';

    function initWizard(form) {
        const allSteps = Array.from(form.querySelectorAll('[data-wizard-step]'));
        const languageBoxes = Array.from(form.querySelectorAll('[data-kind="languages"] input[name="languages"]'));
        const selectAll = form.querySelector('[data-wizard-select-all]');
        const progress = form.querySelector('[data-wizard-progress]');
        let current = 0;

        form.classList.add('content-wizard--active');

        function chosenLanguages() {
            return new Set(languageBoxes.filter((box) => box.checked).map((box) => box.value));
        }

        function activeSteps() {
            const chosen = chosenLanguages();
            return allSteps.filter((step) => step.dataset.kind !== 'translation' || chosen.has(step.dataset.language));
        }

        function renumber(steps) {
            steps.forEach((step, index) => {
                step.querySelector('[data-wizard-step-number]').textContent = String(index + 1);
            });
        }

        function show(index, focus) {
            const steps = activeSteps();
            current = Math.max(0, Math.min(index, steps.length - 1));
            renumber(steps);
            allSteps.forEach((step) => {
                step.hidden = step !== steps[current];
            });
            progress.textContent = interpolate(gettext('Schritt %(current)s von %(total)s'),
                {current: current + 1, total: steps.length}, true);
            if (focus) {
                steps[current].querySelector('legend').focus();
            }
        }

        // In the HTML view (base.html) the text lives in a textarea; Quill only gets it when switching back.
        function htmlSource(editor) {
            return quillHtmlModes.get(editor.closest('.content_editor'));
        }

        function hasVisibleText(editor) {
            const source = htmlSource(editor);
            const content = source ? new DOMParser().parseFromString(source.value, 'text/html').body : editor;
            return content.textContent.replace(/\u00a0/g, ' ').trim() !== '';
        }

        function reportStepError(step, message) {
            let notice = step.querySelector('.wizard-step-error');
            if (!message) {
                if (notice) notice.remove();
                return true;
            }
            if (!notice) {
                notice = document.createElement('p');
                notice.className = 'error-message wizard-step-error';
                notice.setAttribute('role', 'alert');
                step.querySelector('.wizard-navigation').before(notice);
            }
            notice.textContent = message;
            return false;
        }

        function validateStep(step) {
            if (step.dataset.kind === 'languages') {
                return reportStepError(step, chosenLanguages().size ? '' : gettext('Wähle mindestens eine Sprache aus.'));
            }
            for (const input of step.querySelectorAll('input[name]:not([type=hidden]), select[name], textarea[name]')) {
                if (input.type !== 'checkbox' && step.dataset.kind === 'translation' && !input.value.trim()) {
                    input.focus();
                    return reportStepError(step, gettext('Bitte fülle alle Felder dieses Schritts aus.'));
                }
                if (!input.checkValidity()) {
                    input.reportValidity();
                    return false;
                }
            }
            for (const editor of step.querySelectorAll('.ql-editor')) {
                if (step.dataset.kind === 'translation' && !hasVisibleText(editor)) {
                    (htmlSource(editor) || editor).focus();
                    return reportStepError(step, gettext('Bitte fülle alle Felder dieses Schritts aus.'));
                }
            }
            return reportStepError(step, '');
        }

        function syncSelectAll() {
            if (!selectAll) return;
            const checked = languageBoxes.filter((box) => box.checked).length;
            selectAll.checked = checked === languageBoxes.length;
            selectAll.indeterminate = checked > 0 && checked < languageBoxes.length;
        }

        if (selectAll) {
            selectAll.addEventListener('change', () => {
                languageBoxes.forEach((box) => {
                    box.checked = selectAll.checked;
                });
                show(current, false);
            });
        }
        languageBoxes.forEach((box) => box.addEventListener('change', () => {
            syncSelectAll();
            show(current, false);
        }));

        form.querySelectorAll('[data-wizard-next]').forEach((button) => button.addEventListener('click', () => {
            if (validateStep(activeSteps()[current])) show(current + 1, true);
        }));
        form.querySelectorAll('[data-wizard-back]').forEach((button) => button.addEventListener('click', () => {
            show(current - 1, true);
        }));
        form.querySelectorAll('[data-wizard-goto]').forEach((link) => link.addEventListener('click', (event) => {
            const target = form.querySelector(link.getAttribute('href'));
            const index = activeSteps().indexOf(target);
            if (index >= 0) {
                event.preventDefault();
                show(index, true);
            }
        }));

        allSteps.forEach((step) => step.querySelector('legend').setAttribute('tabindex', '-1'));
        syncSelectAll();
        const initial = form.querySelector('#wizard-step-' + form.dataset.initialStep);
        show(Math.max(0, activeSteps().indexOf(initial)), false);
        const summary = form.querySelector('[data-wizard-error-summary]');
        if (summary) summary.focus();
    }

    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('[data-content-wizard]').forEach(initWizard);
    });
})();
