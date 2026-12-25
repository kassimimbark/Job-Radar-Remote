(() => {
  'use strict';

  const CATEGORY_ORDER = [
    'vacation-teaching',
    'emploi-public-maroc',
    'instructional-design',
    'ai-data-edtech',
    'python-web-dev',
  ];

  const CATEGORY_LABELS = {
    'vacation-teaching': 'Vacation & Formation IA',
    'emploi-public-maroc': 'Emploi Public (État — Maroc)',
    'instructional-design': 'Instructional Design & E-learning',
    'ai-data-edtech': 'IA & Data / EdTech',
    'python-web-dev': 'Développement Python / Web',
  };

  const MODALITY_LABELS = {
    presentiel: 'Présentiel',
    remote: 'À distance',
    hybride: 'Hybride',
  };

  const SECTOR_LABELS = {
    public: 'Public (État)',
    prive: 'Privé',
  };

  const state = {
    allJobs: [],
    availableDates: [],
    selectedDate: 'latest',
    selectedScope: 'all',
    selectedModality: 'all',
    selectedSector: 'all',
    selectedCategory: 'all',
    searchQuery: '',
  };

  const els = {
    updatedAt: document.getElementById('updated-at'),
    visibleCount: document.getElementById('visible-count'),
    searchInput: document.getElementById('search-input'),
    clearSearch: document.getElementById('clear-search'),
    dateSelect: document.getElementById('date-select'),
    scopeTabs: document.querySelectorAll('#scope-filters .scope-btn'),
    modalitySelect: document.getElementById('modality-select'),
    sectorSelect: document.getElementById('sector-select'),
    categoryTabs: document.querySelectorAll('#category-filters .tab-btn'),
    loadingState: document.getElementById('loading-state'),
    errorState: document.getElementById('error-state'),
    emptyState: document.getElementById('empty-state'),
    resetFilters: document.getElementById('reset-filters'),
    jobsContainer: document.getElementById('jobs-container'),
    themeToggle: document.getElementById('theme-toggle'),
    themeToggleLabel: document.getElementById('theme-toggle-label'),
  };

  function formatDateTime(isoStr) {
    if (!isoStr) return '—';
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return new Intl.DateTimeFormat('fr-FR', {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(d);
  }

  function formatShortDate(isoStr) {
    if (!isoStr) return '';
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return '';
    return new Intl.DateTimeFormat('fr-FR', {
      day: '2-digit',
      month: 'short',
    }).format(d);
  }

  function formatArchiveOption(dateStr) {
    const d = new Date(`${dateStr}T00:00:00Z`);
    if (Number.isNaN(d.getTime())) return dateStr;
    const formatted = new Intl.DateTimeFormat('fr-FR', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      timeZone: 'UTC',
    }).format(d);
    return `${formatted} (${dateStr})`;
  }

  function populateDateSelect(dates) {
    const currentValue = state.selectedDate;
    els.dateSelect.innerHTML = '';

    const latestOpt = document.createElement('option');
    latestOpt.value = 'latest';
    latestOpt.textContent = 'Vue récente (latest.json)';
    els.dateSelect.appendChild(latestOpt);

    for (const dateStr of dates) {
      const opt = document.createElement('option');
      opt.value = dateStr;
      opt.textContent = formatArchiveOption(dateStr);
      els.dateSelect.appendChild(opt);
    }

    if (currentValue === 'latest' || dates.includes(currentValue)) {
      els.dateSelect.value = currentValue;
    } else {
      els.dateSelect.value = 'latest';
      state.selectedDate = 'latest';
    }
  }

  function matchesSearch(job, query) {
    if (!query) return true;
    const q = query.toLowerCase();
    const haystack = [
      job.title,
      job.company,
      job.location,
      job.source,
      job.description,
      job.category_label,
      ...(job.matched_keywords || []),
      ...(job.tags || []),
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    return haystack.includes(q);
  }

  function updateScopeCounts(searchFilteredJobs) {
    const counts = {
      all: searchFilteredJobs.length,
      maroc: 0,
      international: 0,
    };
    for (const job of searchFilteredJobs) {
      const s = job.scope || 'international';
      if (Object.prototype.hasOwnProperty.call(counts, s)) {
        counts[s] += 1;
      }
    }
    for (const [scope, count] of Object.entries(counts)) {
      const badge = document.querySelector(`[data-scope-count="${scope}"]`);
      if (badge) badge.textContent = String(count);
    }
  }

  function updateCategoryCounts(baseFilteredJobs) {
    const counts = {
      all: baseFilteredJobs.length,
      'vacation-teaching': 0,
      'emploi-public-maroc': 0,
      'instructional-design': 0,
      'ai-data-edtech': 0,
      'python-web-dev': 0,
    };

    for (const job of baseFilteredJobs) {
      if (Object.prototype.hasOwnProperty.call(counts, job.category)) {
        counts[job.category] += 1;
      }
    }

    for (const [cat, count] of Object.entries(counts)) {
      const badge = document.querySelector(`[data-count-for="${cat}"]`);
      if (badge) badge.textContent = String(count);
    }
  }

  function createJobCard(job) {
    const card = document.createElement('article');
    card.className = 'job-card';

    const top = document.createElement('div');
    top.className = 'job-card-top';

    const badge = document.createElement('span');
    badge.className = `cat-badge cat-badge--${job.category || 'python-web-dev'}`;
    badge.textContent = job.category_label || CATEGORY_LABELS[job.category] || 'Remote';

    const sourceDate = document.createElement('span');
    sourceDate.className = 'job-source-date';
    const shortDate = formatShortDate(job.published_at || job.fetched_at);
    sourceDate.textContent = shortDate ? `${job.source} • ${shortDate}` : job.source;

    top.append(badge, sourceDate);

    const metaPills = document.createElement('div');
    metaPills.className = 'job-meta-pills';

    const scopePill = document.createElement('span');
    const isMaroc = job.scope === 'maroc';
    scopePill.className = `meta-pill ${isMaroc ? 'meta-pill--maroc' : 'meta-pill--intl'}`;
    scopePill.textContent = isMaroc ? 'Maroc' : 'International';
    metaPills.appendChild(scopePill);

    if (job.modality) {
      const modPill = document.createElement('span');
      modPill.className = 'meta-pill';
      modPill.textContent = MODALITY_LABELS[job.modality] || job.modality;
      metaPills.appendChild(modPill);
    }

    if (job.sector) {
      const secPill = document.createElement('span');
      secPill.className = `meta-pill ${job.sector === 'public' ? 'meta-pill--public' : ''}`;
      secPill.textContent = SECTOR_LABELS[job.sector] || job.sector;
      metaPills.appendChild(secPill);
    }

    const title = document.createElement('h3');
    title.className = 'job-title';
    const titleLink = document.createElement('a');
    titleLink.href = job.link;
    titleLink.target = '_blank';
    titleLink.rel = 'noopener noreferrer';
    titleLink.textContent = job.title;
    title.appendChild(titleLink);

    const companyRow = document.createElement('div');
    companyRow.className = 'job-company-row';
    const company = document.createElement('span');
    company.className = 'job-company';
    company.textContent = job.company || 'Entreprise non précisée';
    const loc = document.createElement('span');
    loc.className = 'job-location';
    loc.textContent = `• ${job.location || 'Remote'}`;
    companyRow.append(company, loc);

    const desc = document.createElement('p');
    desc.className = 'job-desc';
    desc.textContent = job.description || 'Aucune description courte disponible.';

    card.append(top, metaPills, title, companyRow, desc);

    const keywords = (job.matched_keywords && job.matched_keywords.length > 0)
      ? job.matched_keywords
      : (job.tags || []);
    if (keywords.length > 0) {
      const tagsWrap = document.createElement('div');
      tagsWrap.className = 'job-tags';
      for (const kw of keywords.slice(0, 4)) {
        const tag = document.createElement('span');
        tag.className = 'job-tag';
        tag.textContent = kw;
        tagsWrap.appendChild(tag);
      }
      card.appendChild(tagsWrap);
    }

    const footer = document.createElement('div');
    footer.className = 'job-card-footer';
    const cta = document.createElement('a');
    cta.className = 'job-cta';
    cta.href = job.link;
    cta.target = '_blank';
    cta.rel = 'noopener noreferrer';
    cta.textContent = "Voir l'offre ↗";
    footer.appendChild(cta);
    card.appendChild(footer);

    return card;
  }

  function render() {
    const searchFiltered = state.allJobs.filter((job) =>
      matchesSearch(job, state.searchQuery)
    );
    updateScopeCounts(searchFiltered);

    const baseFiltered = searchFiltered.filter((job) => {
      if (state.selectedScope !== 'all' && (job.scope || 'international') !== state.selectedScope) {
        return false;
      }
      if (state.selectedModality !== 'all' && (job.modality || 'remote') !== state.selectedModality) {
        return false;
      }
      if (state.selectedSector !== 'all' && (job.sector || 'prive') !== state.selectedSector) {
        return false;
      }
      return true;
    });

    updateCategoryCounts(baseFiltered);

    const visibleJobs =
      state.selectedCategory === 'all'
        ? baseFiltered
        : baseFiltered.filter((j) => j.category === state.selectedCategory);

    els.visibleCount.textContent = String(visibleJobs.length);
    els.jobsContainer.innerHTML = '';

    if (visibleJobs.length === 0) {
      els.emptyState.hidden = false;
      return;
    }

    els.emptyState.hidden = true;

    const categoriesToRender =
      state.selectedCategory === 'all'
        ? CATEGORY_ORDER
        : [state.selectedCategory];

    for (const catId of categoriesToRender) {
      const catJobs = visibleJobs.filter((j) => j.category === catId);
      if (catJobs.length === 0) continue;

      const section = document.createElement('section');
      section.className = 'category-section';

      const header = document.createElement('div');
      header.className = 'category-section-header';

      const h2 = document.createElement('h2');
      h2.className = 'category-section-title';
      h2.textContent = CATEGORY_LABELS[catId] || catId;

      const countSpan = document.createElement('span');
      countSpan.className = 'category-section-count';
      countSpan.textContent = `${catJobs.length} offre${catJobs.length > 1 ? 's' : ''}`;

      header.append(h2, countSpan);

      const grid = document.createElement('div');
      grid.className = 'jobs-grid';
      for (const job of catJobs) {
        grid.appendChild(createJobCard(job));
      }

      section.append(header, grid);
      els.jobsContainer.appendChild(section);
    }
  }

  async function loadDataset(target) {
    els.loadingState.hidden = false;
    els.errorState.hidden = true;
    els.emptyState.hidden = true;
    els.jobsContainer.innerHTML = '';

    const url =
      target === 'latest'
        ? './data/latest.json'
        : `./data/archive/${encodeURIComponent(target)}.json`;

    try {
      const resp = await fetch(url, { cache: 'no-store' });
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} lors du chargement de ${url}`);
      }
      const data = await resp.json();

      state.allJobs = Array.isArray(data.jobs) ? data.jobs : [];
      els.updatedAt.textContent = formatDateTime(data.updated_at);

      if (target === 'latest' && Array.isArray(data.available_dates)) {
        state.availableDates = data.available_dates;
        populateDateSelect(state.availableDates);
      }

      els.loadingState.hidden = true;
      render();
    } catch (err) {
      els.loadingState.hidden = true;
      els.errorState.hidden = false;
      els.errorState.textContent =
        `Impossible de charger les données locales (${err.message}). ` +
        `Vérifiez que le script Python a bien généré data/latest.json.`;
    }
  }

  function bindEvents() {
    els.searchInput.addEventListener('input', (e) => {
      state.searchQuery = e.target.value.trim();
      els.clearSearch.hidden = state.searchQuery.length === 0;
      render();
    });

    els.clearSearch.addEventListener('click', () => {
      els.searchInput.value = '';
      state.searchQuery = '';
      els.clearSearch.hidden = true;
      els.searchInput.focus();
      render();
    });

    els.dateSelect.addEventListener('change', (e) => {
      state.selectedDate = e.target.value;
      loadDataset(state.selectedDate);
    });

    els.scopeTabs.forEach((btn) => {
      btn.addEventListener('click', () => {
        const scope = btn.dataset.scope;
        if (!scope || scope === state.selectedScope) return;
        state.selectedScope = scope;

        els.scopeTabs.forEach((b) => {
          const active = b === btn;
          b.classList.toggle('is-active', active);
          b.setAttribute('aria-selected', String(active));
        });

        render();
      });
    });

    els.modalitySelect.addEventListener('change', (e) => {
      state.selectedModality = e.target.value;
      render();
    });

    els.sectorSelect.addEventListener('change', (e) => {
      state.selectedSector = e.target.value;
      render();
    });

    els.categoryTabs.forEach((btn) => {
      btn.addEventListener('click', () => {
        const cat = btn.dataset.category;
        if (!cat || cat === state.selectedCategory) return;
        state.selectedCategory = cat;

        els.categoryTabs.forEach((b) => {
          const active = b === btn;
          b.classList.toggle('is-active', active);
          b.setAttribute('aria-selected', String(active));
        });

        render();
      });
    });

    els.resetFilters.addEventListener('click', () => {
      els.searchInput.value = '';
      state.searchQuery = '';
      els.clearSearch.hidden = true;
      state.selectedScope = 'all';
      state.selectedModality = 'all';
      state.selectedSector = 'all';
      state.selectedCategory = 'all';
      els.modalitySelect.value = 'all';
      els.sectorSelect.value = 'all';

      els.scopeTabs.forEach((b) => {
        const active = b.dataset.scope === 'all';
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-selected', String(active));
      });

      els.categoryTabs.forEach((b) => {
        const active = b.dataset.category === 'all';
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-selected', String(active));
      });

      render();
    });
    els.themeToggle.addEventListener('click', () => {
      const isDark = document.documentElement.dataset.theme === 'dark';
      applyTheme(isDark ? 'light' : 'dark');
    });
  }

  function applyTheme(theme) {
    const isDark = theme === 'dark';
    document.documentElement.dataset.theme = isDark ? 'dark' : 'light';
    if (els.themeToggle) {
      els.themeToggle.setAttribute('aria-pressed', String(isDark));
      els.themeToggle.setAttribute(
        'aria-label',
        isDark ? 'Activer le mode clair' : 'Activer le mode sombre'
      );
    }
    if (els.themeToggleLabel) {
      els.themeToggleLabel.textContent = isDark ? 'Clair' : 'Sombre';
    }
    try {
      localStorage.setItem('theme', isDark ? 'dark' : 'light');
    } catch (_) {
      // Ignore storage errors in restricted contexts
    }
  }

  function initTheme() {
    let saved = null;
    try {
      saved = localStorage.getItem('theme');
    } catch (_) {
      saved = null;
    }
    if (saved === 'dark' || saved === 'light') {
      applyTheme(saved);
      return;
    }
    const prefersDark =
      window.matchMedia &&
      window.matchMedia('(prefers-color-scheme: dark)').matches;
    applyTheme(prefersDark ? 'dark' : 'light');
  }

  initTheme();
  bindEvents();
  loadDataset('latest');
})();
