class PaginationTable {
    constructor(config = {}) {
        this.config = config;

        this.table = this.resolveTable(config);
        if (this.table && this.table.paginationTableInstance) {
            return this.table.paginationTableInstance;
        }

        this.rows = this.resolveRows(config);
        if (!this.table && this.rows.length) {
            this.table = this.rows[0].closest('table');
        }
        this.scope = this.resolveScope(config);
        this.paginationEnabled = config.pagination !== false && !this.table?.closest(
            '[data-no-pagination="true"], [data-table-pagination="false"]'
        ) && !hasEditableTableFields(this.table);
        this.controls = this.table ? ensureTableControls(this.table, this.paginationEnabled) : null;
        this.sortColumn = null;
        this.sortDirection = 'asc';
        this.hasSorted = false;
        this.collator = new Intl.Collator('pl', { numeric: true, sensitivity: 'base' });
        this.rowPositions = new Map(this.rows.map((row, index) => [row, index]));

        if (this.table) {
            this.table.dataset.paginationInitialized = 'true';
            this.table.paginationTableInstance = this;
        }

        this.searchInput = this.resolveElement(config.searchInputId, [
            'input[type="search"]',
            'input[data-table-search]',
            '.table-search',
            '.table-footer-controls input[type="text"]',
            '.filter-bar input[type="text"]'
        ]);

        this.filterSelect = this.resolveElement(config.filterSelectId, [
            'select[data-table-filter]',
            '.table-filter',
            '.table-footer-controls select[data-filter]',
            '.table-footer-controls select[id*="status" i]',
            '.table-footer-controls select[id*="filter" i]',
            '.filter-bar select[id*="status" i]',
            '.filter-bar select[id*="filter" i]'
        ]);

        this.limitSelect = this.resolveElement(config.limitSelectId, [
            'select[data-table-limit]',
            '.table-limit',
            '.table-footer-controls select[id*="limit" i]',
            '.table-footer-controls select[id*="per-page" i]',
            '.table-footer-controls select[id*="page" i]'
        ]);

        this.paginationContainer = this.paginationEnabled
            ? this.resolvePaginationContainer(config.paginationContainerId) : null;

        this.currentPage = 1;
        this.limit = this.getInitialLimit();
        this.filteredRows = [...this.rows];

        this.prepareControlsLayout();

        if (!this.rows.length) {
            return;
        }

        this.prepareRows();
        this.prepareSorting();
        this.initEvents();
        this.filterData();
    }

    resolveTable(config) {
        if (config.tableId) {
            const table = document.getElementById(config.tableId);
            if (table) return table;
        }

        if (config.tableSelector) {
            const table = document.querySelector(config.tableSelector);
            if (table) return table;
        }

        if (config.rowSelector) {
            const row = document.querySelector(config.rowSelector);
            if (row) return row.closest('table');
        }

        return null;
    }

    filterDataRows(rows) {
        return rows.filter((row) => {
            if (row.dataset.paginationEmpty === 'true') return false;
            if (row.querySelector('.empty-table')) return false;
            return row.cells.length > 0 && !row.querySelector('td[colspan], td[rowspan]');
        });
    }

    resolveRows(config) {
        if (config.rowSelector) {
            const root = this.table || document;
            const rows = this.filterDataRows(Array.from(root.querySelectorAll(config.rowSelector)));
            if (rows.length) return rows;
        }

        const table = this.table || (config.tableId ? document.getElementById(config.tableId) : null);
        if (table) {
            return this.filterDataRows(Array.from(table.querySelectorAll('tbody tr')));
        }

        return [];
    }

    resolveScope(config) {
        if (config.scopeSelector) {
            const scope = document.querySelector(config.scopeSelector);
            if (scope) return scope;
        }

        if (this.table) {
            return (
                this.table.closest('.panel') ||
                this.table.closest('.table-panel') ||
                this.table.parentElement ||
                document
            );
        }

        return document;
    }

    resolveElement(id, fallbackSelectors = []) {
        if (id) {
            const element = document.getElementById(id);
            if (element && (!element.dataset.tableOwner || element.dataset.tableOwner === this.table?.id)) {
                element.dataset.tableOwner = this.table?.id || '';
                return element;
            }
        }

        for (const selector of fallbackSelectors) {
            const element = this.controls?.querySelector(selector);
            if (element) return element;
        }

        return null;
    }

    resolvePaginationContainer(id) {
        if (id) {
            const element = document.getElementById(id);
            if (element && (!element.dataset.tableOwner || element.dataset.tableOwner === this.table?.id)) {
                element.dataset.tableOwner = this.table?.id || '';
                return element;
            }
        }

        let element = findTableControl(this.table,
            '[data-table-pagination], .pagination-controls, .pagination-container');

        if (element) {
            element.dataset.tableOwner = this.table.id;
            return element;
        }

        if (this.table) {
            element = document.createElement('div');
            element.className = 'pagination-controls';
            element.dataset.tableOwner = this.table.id;
            const tableWrapper = this.table.closest('.table-scroll, .overflow-x-auto') || this.table;
            tableWrapper.insertAdjacentElement('afterend', element);
            return element;
        }

        return null;
    }

    getInitialLimit() {
        if (!this.limitSelect) return 10;

        const value = parseInt(this.limitSelect.value, 10);
        return Number.isNaN(value) || value <= 0 ? 10 : value;
    }

    prepareControlsLayout() {
        const controls = this.controls;
        const tableWrapper = this.table
            ? this.table.closest('.table-scroll, .overflow-x-auto')
            : null;

        if (controls && tableWrapper) {
            if (controls.nextElementSibling !== tableWrapper) {
                tableWrapper.parentNode.insertBefore(controls, tableWrapper);
            }
        }

        if (this.searchInput && !this.searchInput.placeholder) {
            this.searchInput.placeholder = 'Wpisz szukaną frazę...';
        }

        if (this.searchInput) {
            this.searchInput.setAttribute('autocomplete', 'off');
        }
    }

    prepareRows() {
        this.rows.forEach((row) => {
            if (!row.dataset.originalDisplay) {
                row.dataset.originalDisplay = row.style.display || '';
            }

            if (!row.dataset.search) {
                row.dataset.search = row.textContent.trim();
            }

            if (!row.dataset.filter) {
                row.dataset.filter =
                    row.dataset.status ||
                    row.dataset.type ||
                    row.dataset.category ||
                    'ALL';
            }
        });
    }

    initEvents() {
        if (this.searchInput && this.searchInput.dataset.tableManagerSearchBound !== 'true') {
            this.searchInput.dataset.tableManagerSearchBound = 'true';
            this.searchInput.addEventListener('input', () => this.filterData());
        }

        if (this.filterSelect && this.filterSelect.dataset.tableManagerFilterBound !== 'true') {
            this.filterSelect.dataset.tableManagerFilterBound = 'true';
            this.filterSelect.addEventListener('change', () => this.filterData());
        }

        if (this.limitSelect && this.limitSelect.dataset.tableManagerLimitBound !== 'true') {
            this.limitSelect.dataset.tableManagerLimitBound = 'true';
            this.limitSelect.addEventListener('change', (event) => {
                const value = parseInt(event.target.value, 10);
                this.limit = Number.isNaN(value) || value <= 0 ? 10 : value;
                this.currentPage = 1;
                this.filterData();
            });
        }
    }

    normalize(value) {
        return String(value || '')
            .toLowerCase()
            .trim()
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '');
    }

    prepareSorting() {
        if (!this.table || this.table.closest('[data-table-sort="false"]') ||
            hasOrderSensitiveTableFields(this.table) || this.table.tHead?.rows.length !== 1) return;

        this.sortColumns = Array.from(this.table.tHead.rows[0].cells).flatMap((header, index) => {
            const label = header.textContent.trim();
            if (!label || header.colSpan !== 1 || header.dataset.sortType === 'none' ||
                /^(akcje|wybór|usuń|gotowe)$/i.test(label) ||
                header.querySelector('input, button, select, a') ||
                this.rows.some((row) => row.cells[index]?.querySelector('input[type="checkbox"], input[type="radio"]'))) {
                return [];
            }

            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'table-sort-button';
            button.append(...header.childNodes);
            const indicator = document.createElement('span');
            indicator.className = 'table-sort-indicator';
            indicator.setAttribute('aria-hidden', 'true');
            button.appendChild(indicator);
            header.appendChild(button);
            header.classList.add('table-sortable');
            button.addEventListener('click', () => this.setSorting(index,
                this.sortColumn === index && this.sortDirection === 'asc' ? 'desc' : 'asc'));
            return [{ index, header, button, indicator, label, type: header.dataset.sortType || 'auto' }];
        });

        if (!this.sortColumns.length || !this.controls) return;

        const createSelect = (suffix, labelText, options) => {
            const control = document.createElement('div');
            control.className = 'table-control table-sort-control';
            const label = document.createElement('label');
            label.htmlFor = `${this.table.id}-${suffix}`;
            label.textContent = labelText;
            const select = document.createElement('select');
            select.id = label.htmlFor;
            select.append(...options.map(([value, text]) => new Option(text, value)));
            control.append(label, select);
            this.controls.appendChild(control);
            return select;
        };
        this.sortSelect = createSelect('sort-column', 'Sortuj według', [
            ['', 'Kolejność domyślna'], ...this.sortColumns.map((column) => [String(column.index), column.label])
        ]);
        this.directionSelect = createSelect('sort-direction', 'Kierunek', [['asc', 'Rosnąco ↑'], ['desc', 'Malejąco ↓']]);
        this.sortSelect.addEventListener('change', () => this.setSorting(
            this.sortSelect.value === '' ? null : Number(this.sortSelect.value), this.directionSelect.value));
        this.directionSelect.addEventListener('change', () => this.setSorting(this.sortColumn, this.directionSelect.value));
        this.updateSortControls();
    }

    setSorting(column, direction) {
        this.sortColumn = column;
        this.sortDirection = direction;
        this.hasSorted = true;
        this.updateSortControls();
        this.filterData();
    }

    updateSortControls() {
        this.sortColumns?.forEach((column) => {
            const active = this.sortColumn === column.index;
            column.header.setAttribute('aria-sort', active
                ? (this.sortDirection === 'asc' ? 'ascending' : 'descending') : 'none');
            column.indicator.textContent = active ? (this.sortDirection === 'asc' ? '↑' : '↓') : '↕';
            column.button.setAttribute('aria-label', `${column.label}: sortuj ${
                active && this.sortDirection === 'asc' ? 'malejąco' : 'rosnąco'}`);
        });
        if (this.sortSelect) {
            this.sortSelect.value = this.sortColumn === null ? '' : String(this.sortColumn);
            this.directionSelect.value = this.sortDirection;
            this.directionSelect.disabled = this.sortColumn === null;
        }
    }

    getCellSortText(row, index) {
        const cell = row.cells[index];
        return String(cell?.dataset.sortValue ?? cell?.textContent ?? '').trim();
    }

    isEmptySortValue(value) {
        return /^(?:[-–—]+|brak(?: danych)?|nie liczono)?$/i.test(value);
    }

    parseSortNumber(value) {
        const normalized = value.replace(/[\s\u00a0\u202f]/g, '').replace(/−/g, '-')
            .replace(/(?:PLN|zł)(?:\/(?:kg|t))?$|(?:kg|szt\.?|t|%)$/i, '').replace(',', '.');
        return /^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$/.test(normalized) ? Number(normalized) : NaN;
    }

    parseSortDate(value) {
        // Localized dates are a fallback; templates provide unambiguous ISO values.
        const polish = value.match(/^(\d{2})\.(\d{2})\.(\d{4})(?:[,\s]+(\d{2}:\d{2}(?::\d{2})?))?$/);
        const iso = polish ? `${polish[3]}-${polish[2]}-${polish[1]}T${polish[4] || '00:00:00'}` : value;
        if (!/^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$/.test(iso)) return NaN;
        return Date.parse(iso.length === 10 ? `${iso}T00:00:00` : iso);
    }

    sortFilteredRows() {
        const column = this.sortColumns?.find((candidate) => candidate.index === this.sortColumn);
        if (!column) return;

        const values = new Map(this.filteredRows.map((row) => [row, this.getCellSortText(row, column.index)]));
        const nonEmpty = [...values.values()].filter((value) => !this.isEmptySortValue(value));
        let type = column.type;
        if (type === 'auto') {
            type = nonEmpty.length && nonEmpty.every((value) => Number.isFinite(this.parseSortDate(value))) ? 'date'
                : nonEmpty.length && nonEmpty.every((value) => Number.isFinite(this.parseSortNumber(value))) ? 'number' : 'text';
        }
        const keys = new Map([...values].map(([row, value]) => {
            let key = this.isEmptySortValue(value) ? null : value;
            if (key !== null && type === 'number') key = this.parseSortNumber(key);
            if (key !== null && (type === 'date' || type === 'datetime')) key = this.parseSortDate(key);
            if (typeof key === 'number' && !Number.isFinite(key)) key = null;
            return [row, key];
        }));
        this.filteredRows.sort((left, right) => {
            const a = keys.get(left);
            const b = keys.get(right);
            if (a === null || b === null) {
                if (a !== b) return a === null ? 1 : -1;
            } else {
                const result = typeof a === 'number' ? a - b : this.collator.compare(a, b);
                if (result) return this.sortDirection === 'asc' ? result : -result;
            }
            return this.rowPositions.get(left) - this.rowPositions.get(right);
        });
    }

    getRowSearchText(row) {
        return this.normalize(
            row.dataset.search ||
            row.getAttribute('data-search') ||
            row.textContent ||
            ''
        );
    }

    getRowFilterValue(row) {
        return String(
            row.dataset.filter ||
            row.dataset.status ||
            row.dataset.type ||
            row.dataset.category ||
            'ALL'
        );
    }

    filterData() {
        const query = this.normalize(this.searchInput ? this.searchInput.value : '');
        const filterValue = this.filterSelect ? String(this.filterSelect.value || 'ALL') : 'ALL';

        this.filteredRows = this.rows.filter((row) => {
            const searchData = this.getRowSearchText(row);
            const rowFilterValue = this.getRowFilterValue(row);

            const matchesSearch = !query || searchData.includes(query);
            const matchesFilter =
                filterValue === 'ALL' ||
                filterValue === '' ||
                rowFilterValue === filterValue;

            return matchesSearch && matchesFilter;
        });

        this.currentPage = 1;
        this.sortFilteredRows();
        this.updateTable();
    }

    hideRow(row) {
        row.hidden = true;
        row.style.display = 'none';
        row.classList.add('is-hidden-by-table-manager');
    }

    showRow(row) {
        row.hidden = false;
        row.style.display = row.dataset.originalDisplay || '';
        row.classList.remove('is-hidden-by-table-manager');
    }

    updateTable() {
        if (this.hasSorted) {
            const filtered = new Set(this.filteredRows);
            // Move existing nodes so row listeners, checkbox state and form bindings survive.
            [...this.filteredRows, ...this.rows.filter((row) => !filtered.has(row))]
                .forEach((row) => row.parentNode.appendChild(row));
        }
        this.rows.forEach((row) => this.hideRow(row));

        const totalPages = Math.max(1, Math.ceil(this.filteredRows.length / this.limit));

        if (this.currentPage > totalPages) {
            this.currentPage = totalPages;
        }

        const start = (this.currentPage - 1) * this.limit;
        const end = start + this.limit;
        const rowsToShow = this.paginationEnabled ? this.filteredRows.slice(start, end) : this.filteredRows;

        rowsToShow.forEach((row) => this.showRow(row));

        this.renderEmptyState(rowsToShow.length === 0);
        this.renderPagination();
    }

    renderEmptyState(shouldShow) {
        if (!this.table) return;

        let emptyRow = this.table.querySelector('tr[data-pagination-empty="true"]');
        const columnCount = Math.max(
            1,
            this.table.querySelectorAll('thead th').length ||
            this.table.querySelectorAll('tbody tr:first-child td').length
        );

        if (!emptyRow) {
            emptyRow = document.createElement('tr');
            emptyRow.dataset.paginationEmpty = 'true';
            emptyRow.innerHTML = `<td colspan="${columnCount}" class="empty-table">Brak wyników dla wybranych filtrów.</td>`;
            const tbody = this.table.querySelector('tbody');
            if (tbody) tbody.appendChild(emptyRow);
        }

        emptyRow.hidden = !shouldShow;
        emptyRow.style.display = shouldShow ? '' : 'none';
    }

    renderPagination() {
        if (!this.paginationContainer) return;

        this.paginationContainer.innerHTML = '';
        this.paginationContainer.className = 'pagination-controls';

        const totalRows = this.filteredRows.length;
        const totalPages = Math.ceil(totalRows / this.limit);
        const start = totalRows === 0 ? 0 : (this.currentPage - 1) * this.limit + 1;
        const end = Math.min(this.currentPage * this.limit, totalRows);

        const summary = document.createElement('span');
        summary.className = 'pagination-summary';
        summary.innerText = `Pokazano ${start}-${end} z ${totalRows}`;
        this.paginationContainer.appendChild(summary);

        if (totalPages <= 1) return;

        const buttons = document.createElement('div');
        buttons.className = 'pagination-buttons';

        buttons.appendChild(this.createButton('‹', this.currentPage === 1, () => {
            this.currentPage -= 1;
            this.updateTable();
        }));

        const pages = this.getVisiblePages(totalPages);

        pages.forEach((page) => {
            if (page === '...') {
                const ellipsis = document.createElement('span');
                ellipsis.className = 'pagination-ellipsis';
                ellipsis.innerText = '…';
                buttons.appendChild(ellipsis);
                return;
            }

            buttons.appendChild(this.createButton(String(page), false, () => {
                this.currentPage = page;
                this.updateTable();
            }, page === this.currentPage));
        });

        buttons.appendChild(this.createButton('›', this.currentPage === totalPages, () => {
            this.currentPage += 1;
            this.updateTable();
        }));

        this.paginationContainer.appendChild(buttons);
    }

    getVisiblePages(totalPages) {
        if (totalPages <= 7) {
            return Array.from({ length: totalPages }, (_, index) => index + 1);
        }

        const pages = [1];
        const start = Math.max(2, this.currentPage - 1);
        const end = Math.min(totalPages - 1, this.currentPage + 1);

        if (start > 2) pages.push('...');

        for (let page = start; page <= end; page += 1) {
            pages.push(page);
        }

        if (end < totalPages - 1) pages.push('...');

        pages.push(totalPages);
        return pages;
    }

    createButton(label, disabled, onClick, isActive = false) {
        const button = document.createElement('button');
        button.type = 'button';
        button.innerText = label;
        button.disabled = disabled;
        button.setAttribute('aria-label', this.getButtonLabel(label, isActive));
        if (isActive) {
            button.setAttribute('aria-current', 'page');
        }
        button.className = [
            'pagination-button',
            isActive ? 'is-active' : '',
            disabled ? 'is-disabled' : ''
        ].filter(Boolean).join(' ');

        if (!disabled) {
            button.addEventListener('click', onClick);
        }

        return button;
    }

    getButtonLabel(label, isActive) {
        if (label === '‹') return 'Poprzednia strona';
        if (label === '›') return 'Następna strona';
        return isActive ? `Strona ${label}, aktualna` : `Przejdź do strony ${label}`;
    }
}

function enhanceDataTable(table) {
    if (!table || table.dataset.enhanced === 'true') {
        return;
    }

    table.dataset.enhanced = 'true';
    table.classList.add('data-table');

    const parent = table.parentElement;
    const alreadyWrapped = parent && (
        parent.classList.contains('table-scroll') ||
        parent.classList.contains('data-table-scroll') ||
        parent.classList.contains('overflow-x-auto')
    );

    if (!alreadyWrapped && table.parentNode) {
        const wrapper = document.createElement('div');
        wrapper.className = 'table-scroll';
        table.parentNode.insertBefore(wrapper, table);
        wrapper.appendChild(table);
    }

    const shell = table.closest('.panel, .table-card');
    if (shell) {
        shell.classList.add('table-card');
    }

    const headers = Array.from(table.querySelectorAll('thead th')).map((header) =>
        header.textContent.trim()
    );

    const isEditable = hasEditableTableFields(table);
    const wantsMobileCards = table.dataset.mobileCards === 'true';
    const blocksMobileCards = table.dataset.mobileCards === 'false';

    if (isEditable || table.classList.contains('settlement-table') || table.classList.contains('bulk-event-table')) {
        table.classList.add('wide-table');
    } else if (!blocksMobileCards && (wantsMobileCards || headers.length <= 6)) {
        table.classList.add('mobile-card-table');
    }

    table.querySelectorAll('tbody tr').forEach((row) => {
        if (row.dataset.paginationEmpty === 'true') return;

        Array.from(row.children).forEach((cell, index) => {
            if (headers[index] && !cell.dataset.label) {
                cell.dataset.label = headers[index];
            }
        });
    });
}

function enhanceDataTables() {
    document.querySelectorAll('table').forEach(enhanceDataTable);
    autoInitPaginationTables();
}

function hasEditableTableFields(table) {
    return Boolean(table?.querySelector(
        'input:not([type="hidden"]):not([type="submit"]):not([type="button"]), select, textarea'
    ));
}

function hasOrderSensitiveTableFields(table) {
    return Boolean(table.querySelector(
        'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="checkbox"]):not([type="radio"]), select, textarea'
    ));
}

function autoInitPaginationTables() {
    document.querySelectorAll('table').forEach((table) => {
        if (table.paginationTableInstance) return;
        if (hasOrderSensitiveTableFields(table) || table.closest('[data-table-sort="false"]')) return;
        if (!table.tBodies.length) return;

        new PaginationTable({
            tableId: ensureTableId(table),
            searchInputId: table.dataset.searchInput || null,
            filterSelectId: table.dataset.filterSelect || null,
            limitSelectId: table.dataset.limitSelect || null,
            paginationContainerId: table.dataset.paginationTarget || null
        });
    });
}

function ensureTableId(table) {
    if (!table.id) {
        let index = 1;
        while (document.getElementById(`auto-table-${index}`)) index += 1;
        table.id = `auto-table-${index}`;
    }
    return table.id;
}

function findTableControl(table, selector) {
    if (!table) return null;
    const panel = table.closest('.panel, .table-panel, .table-card, section') || table.parentElement;
    const candidates = Array.from(panel.querySelectorAll(selector));
    const owned = candidates.find((element) => element.dataset.tableOwner === table.id);
    if (owned) return owned;

    const wrapper = table.closest('.table-scroll, .data-table-scroll, .overflow-x-auto') || table;
    const unowned = candidates.filter((element) => !element.dataset.tableOwner && !element.closest('table'));
    return unowned.find((element) => element.previousElementSibling === wrapper || element.nextElementSibling === wrapper) ||
        (panel.querySelectorAll('table').length === 1 ? unowned[0] : null);
}

function ensureTableControls(table, paginationEnabled = true) {
    ensureTableId(table);
    let controls = findTableControl(table, '.table-footer-controls');
    const wrapper = table.closest('.table-scroll, .data-table-scroll, .overflow-x-auto') || table;

    if (!controls) {
        controls = document.createElement('div');
        controls.className = 'table-footer-controls';
        controls.dataset.autoCreated = 'true';

        if (paginationEnabled) {
            const addControl = (suffix, labelText, field) => {
                const control = document.createElement('div');
                control.className = 'table-control';
                const label = document.createElement('label');
                label.htmlFor = `${table.id}-${suffix}`;
                label.textContent = labelText;
                field.id = label.htmlFor;
                control.append(label, field);
                controls.appendChild(control);
            };
            const search = document.createElement('input');
            search.type = 'search';
            search.className = 'table-search';
            search.dataset.tableSearch = '';
            search.placeholder = table.dataset.searchPlaceholder || 'Wpisz szukaną frazę...';
            addControl('search', table.dataset.searchLabel || 'Szukaj', search);
            const limit = document.createElement('select');
            limit.className = 'table-limit';
            limit.dataset.tableLimit = '';
            [10, 25, 50, 100].forEach((value) => limit.add(new Option(String(value), String(value))));
            addControl('limit', table.dataset.limitLabel || 'Na stronę', limit);
        }
    }

    controls.dataset.tableOwner = table.id;
    if (controls.nextElementSibling !== wrapper) wrapper.before(controls);
    return controls;
}

function getResizeText(field) {
    if (field.tagName === 'SELECT') {
        const option = field.options[field.selectedIndex];
        return option ? option.text : '';
    }

    return field.value || field.placeholder || field.getAttribute('aria-label') || '';
}

function resizeAutoField(field) {
    if (!field || field.type === 'checkbox' || field.type === 'radio' || field.type === 'hidden') {
        return;
    }

    const isTableField = Boolean(field.closest('table'));
    const text = getResizeText(field);
    const min = parseInt(field.dataset.autoResizeMin || '', 10) || (field.tagName === 'SELECT' ? 10 : 6);
    const max = parseInt(field.dataset.autoResizeMax || '', 10) || (isTableField ? 44 : 72);
    const width = Math.min(max, Math.max(min, text.length + 2));

    field.style.width = `${width}ch`;
    field.style.maxWidth = '100%';

    if (field.tagName === 'TEXTAREA') {
        field.style.height = 'auto';
        field.style.height = `${Math.max(field.scrollHeight, 44)}px`;
    }
}

function bindAutoResizeField(field) {
    if (!field || field.dataset.autoResizeBound === 'true') return;

    field.dataset.autoResizeBound = 'true';
    field.classList.add('auto-resize-field');
    resizeAutoField(field);

    field.addEventListener('input', () => resizeAutoField(field));
    field.addEventListener('change', () => resizeAutoField(field));
}

function enhanceAutoResizeFields(root = document) {
    const selector = [
        'table input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"])',
        'table select',
        'table textarea',
        '.bulk-event-input',
        '.settlement-input',
        '.form-field input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"])',
        '.form-field select',
        '.form-field textarea'
    ].join(', ');

    root.querySelectorAll(selector).forEach(bindAutoResizeField);
}


document.addEventListener('DOMContentLoaded', () => {
    enhanceDataTables();
    enhanceAutoResizeFields();
});

window.PaginationTable = PaginationTable;
window.enhanceDataTables = enhanceDataTables;
window.enhanceAutoResizeFields = enhanceAutoResizeFields;
