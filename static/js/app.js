/**
 * X Bookmarks Manager - Frontend Application
 */

// State
let state = {
    bookmarks: [],
    categories: [],
    currentCategory: 'all',
    currentView: 'grid',
    searchQuery: '',
    loading: false,
    onboardingStep: 0
};

// Onboarding configuration
const onboardingSteps = [
    {
        target: null,
        title: "Welcome to X Bookmarks Manager!",
        text: "Organize and categorize your X bookmarks with AI. Let's get you started.",
        position: "center"
    },
    {
        target: ".sidebar-section:nth-child(2)",
        title: "Sync & Categorize",
        text: "Click 'Sync Bookmarks' to fetch from X, then 'AI Categorize' to organize them automatically.",
        position: "right"
    },
    {
        target: "#bookmarks-grid",
        title: "Browse & Search",
        text: "Use the search bar to find bookmarks, or click categories in the sidebar to filter. Click any card for details.",
        position: "top"
    }
];

// Check if onboarding should show
function shouldShowOnboarding() {
    return !localStorage.getItem('onboarding_completed');
}

// Start onboarding
function startOnboarding() {
    state.onboardingStep = 0;
    document.getElementById('onboarding-overlay').style.display = 'block';
    showOnboardingStep();
}

// Show current onboarding step
function showOnboardingStep() {
    const step = onboardingSteps[state.onboardingStep];
    const overlay = document.getElementById('onboarding-overlay');
    const tooltip = document.getElementById('onboarding-tooltip');
    const arrow = document.getElementById('onboarding-arrow');
    const prevBtn = document.getElementById('onboarding-prev');
    const nextBtn = document.getElementById('onboarding-next');

    // Update content
    document.getElementById('onboarding-step').textContent = `${state.onboardingStep + 1}/${onboardingSteps.length}`;
    document.getElementById('onboarding-title').textContent = step.title;
    document.getElementById('onboarding-text').textContent = step.text;

    // Update buttons
    prevBtn.classList.toggle('visible', state.onboardingStep > 0);
    nextBtn.textContent = state.onboardingStep === onboardingSteps.length - 1 ? "Get Started" : "Next";

    // Remove previous highlights
    document.querySelectorAll('.onboarding-highlight').forEach(el => {
        el.classList.remove('onboarding-highlight');
    });

    // Position tooltip
    if (step.position === 'center' || !step.target) {
        // Center on screen
        tooltip.style.top = '50%';
        tooltip.style.left = '50%';
        tooltip.style.transform = 'translate(-50%, -50%)';
        arrow.className = 'onboarding-arrow';
        arrow.style.display = 'none';
    } else {
        const target = document.querySelector(step.target);
        if (target) {
            target.classList.add('onboarding-highlight');
            positionTooltip(tooltip, arrow, target, step.position);
        }
    }
}

// Position tooltip relative to target
function positionTooltip(tooltip, arrow, target, position) {
    const rect = target.getBoundingClientRect();
    const tooltipWidth = 320;
    const tooltipHeight = tooltip.offsetHeight || 200;
    const gap = 16;

    tooltip.style.transform = 'none';
    arrow.style.display = 'block';
    arrow.className = 'onboarding-arrow';

    switch (position) {
        case 'right':
            tooltip.style.top = `${rect.top + rect.height / 2 - tooltipHeight / 2}px`;
            tooltip.style.left = `${rect.right + gap}px`;
            arrow.classList.add('left');
            break;
        case 'left':
            tooltip.style.top = `${rect.top + rect.height / 2 - tooltipHeight / 2}px`;
            tooltip.style.left = `${rect.left - tooltipWidth - gap}px`;
            arrow.classList.add('right');
            break;
        case 'bottom':
            tooltip.style.top = `${rect.bottom + gap}px`;
            tooltip.style.left = `${rect.left + rect.width / 2 - tooltipWidth / 2}px`;
            arrow.classList.add('top');
            break;
        case 'top':
            tooltip.style.top = `${rect.top - tooltipHeight - gap}px`;
            tooltip.style.left = `${rect.left + rect.width / 2 - tooltipWidth / 2}px`;
            arrow.classList.add('bottom');
            break;
    }

    // Keep tooltip on screen
    const tooltipRect = tooltip.getBoundingClientRect();
    if (tooltipRect.left < 10) {
        tooltip.style.left = '10px';
    }
    if (tooltipRect.top < 10) {
        tooltip.style.top = '10px';
    }
}

// Next onboarding step
function nextOnboardingStep() {
    if (state.onboardingStep < onboardingSteps.length - 1) {
        state.onboardingStep++;
        showOnboardingStep();
    } else {
        completeOnboarding();
    }
}

// Previous onboarding step
function prevOnboardingStep() {
    if (state.onboardingStep > 0) {
        state.onboardingStep--;
        showOnboardingStep();
    }
}

// Skip onboarding
function skipOnboarding() {
    completeOnboarding();
}

// Complete onboarding
function completeOnboarding() {
    localStorage.setItem('onboarding_completed', 'true');
    document.getElementById('onboarding-overlay').style.display = 'none';
    document.querySelectorAll('.onboarding-highlight').forEach(el => {
        el.classList.remove('onboarding-highlight');
    });
    showToast('Tour complete! Click the ? button anytime to restart.', 'success');
}

// API Helper
async function api(endpoint, options = {}) {
    const response = await fetch(`/api${endpoint}`, {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers
        },
        ...options
    });

    if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || 'API request failed');
    }

    return response.json();
}

// Toast notifications
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 4000);
}

// Loading state
function setLoading(loading) {
    state.loading = loading;
    document.getElementById('loading').style.display = loading ? 'flex' : 'none';
    document.getElementById('bookmarks-grid').style.display = loading ? 'none' : 'grid';
}

// Initialize
async function init() {
    await Promise.all([
        loadCategories(),
        loadBookmarks(),
        loadStats(),
        checkAuthStatus(),
        checkUserSession()
    ]);

    // Show onboarding for first-time users
    if (shouldShowOnboarding()) {
        setTimeout(() => startOnboarding(), 500);
    }
}

// Check user session
async function checkUserSession() {
    try {
        const response = await fetch('/api/user/session');
        const data = await response.json();
        if (data.authenticated) {
            document.getElementById('user-email').textContent = data.username;
        } else {
            window.location.href = '/login';
        }
    } catch (error) {
        console.error('Session check failed:', error);
    }
}

// Logout
async function logout() {
    try {
        await fetch('/api/user/logout', { method: 'POST' });
        window.location.href = '/login';
    } catch (error) {
        console.error('Logout failed:', error);
        window.location.href = '/login';
    }
}

// Load categories
async function loadCategories() {
    try {
        const data = await api('/categories');
        state.categories = data.categories;
        renderCategories();
    } catch (error) {
        console.error('Failed to load categories:', error);
    }
}

// Render categories in sidebar
function renderCategories() {
    const container = document.getElementById('category-list');

    // Add "All" category
    let html = `
        <div class="category-item ${state.currentCategory === 'all' ? 'active' : ''}"
             onclick="filterByCategory('all')">
            <div class="category-dot" style="background: var(--accent)"></div>
            <span class="category-name">All Bookmarks</span>
            <span class="category-count">${state.bookmarks.length}</span>
        </div>
    `;

    // Add each category
    for (const cat of state.categories) {
        html += `
            <div class="category-item ${state.currentCategory === cat.name ? 'active' : ''}"
                 onclick="filterByCategory('${cat.name}')">
                <div class="category-dot" style="background: ${cat.color}"></div>
                <span class="category-name">${formatCategoryName(cat.name)}</span>
                <span class="category-count">${cat.bookmark_count || 0}</span>
            </div>
        `;
    }

    container.innerHTML = html;
}

// Format category name
function formatCategoryName(name) {
    return name.split('_').map(word =>
        word.charAt(0).toUpperCase() + word.slice(1)
    ).join(' ');
}

// Load bookmarks
async function loadBookmarks(category = null, search = null) {
    setLoading(true);
    try {
        let endpoint = '/bookmarks?limit=100';
        if (category && category !== 'all') {
            endpoint += `&category=${encodeURIComponent(category)}`;
        }
        if (search) {
            endpoint += `&search=${encodeURIComponent(search)}`;
        }

        const data = await api(endpoint);
        state.bookmarks = data.bookmarks;
        renderBookmarks();
        updateTotalCount();
    } catch (error) {
        console.error('Failed to load bookmarks:', error);
        showToast('Failed to load bookmarks', 'error');
    } finally {
        setLoading(false);
    }
}

// Render bookmarks
function renderBookmarks() {
    const container = document.getElementById('bookmarks-grid');
    const emptyState = document.getElementById('empty-state');

    if (state.bookmarks.length === 0) {
        container.innerHTML = '';
        emptyState.style.display = 'flex';
        return;
    }

    emptyState.style.display = 'none';
    container.className = `bookmarks-grid ${state.currentView === 'list' ? 'list-view' : ''}`;

    container.innerHTML = state.bookmarks.map(bookmark => `
        <div class="bookmark-card" onclick="openBookmarkDetail('${bookmark.id}')">
            <div class="bookmark-author">
                <div class="author-avatar">
                    ${(bookmark.author_name || 'U').charAt(0).toUpperCase()}
                </div>
                <div class="author-info">
                    <div class="author-name">${escapeHtml(bookmark.author_name || 'Unknown')}</div>
                    <div class="author-username">@${escapeHtml(bookmark.author_username || 'unknown')}</div>
                </div>
            </div>

            <div class="bookmark-text">${escapeHtml(bookmark.text)}</div>

            <div class="bookmark-meta">
                <span class="tag category">${formatCategoryName(bookmark.category || 'uncategorized')}</span>
                ${(bookmark.tags || []).slice(0, 3).map(tag =>
                    `<span class="tag">${escapeHtml(tag)}</span>`
                ).join('')}
                ${bookmark.research_status === 'completed' ?
                    '<span class="research-badge">Researched</span>' :
                    bookmark.urls && bookmark.urls.length > 0 ?
                    '<span class="research-badge pending">Has URLs</span>' : ''
                }
            </div>

            <div class="bookmark-footer">
                <span>${formatDate(bookmark.created_at)}</span>
                <div class="bookmark-actions" onclick="event.stopPropagation()">
                    <button onclick="openTweet('${bookmark.tweet_url}')" title="Open on X">
                        🔗
                    </button>
                    <button onclick="triggerResearch('${bookmark.id}')" title="Research URLs">
                        🔍
                    </button>
                </div>
            </div>
        </div>
    `).join('');
}

// Load stats
async function loadStats() {
    try {
        const stats = await api('/bookmarks/stats');
        document.getElementById('stat-total').textContent = stats.total_bookmarks;
        document.getElementById('stat-processed').textContent = stats.processed_bookmarks;
        document.getElementById('stat-researched').textContent = stats.researched_bookmarks;
        document.getElementById('total-count').textContent = stats.total_bookmarks;
    } catch (error) {
        console.error('Failed to load stats:', error);
    }
}

// Update total count
function updateTotalCount() {
    document.getElementById('total-count').textContent = state.bookmarks.length;
}

// Check auth status
async function checkAuthStatus() {
    const statusEl = document.getElementById('auth-status');
    try {
        const data = await api('/auth/status');
        if (data.authenticated) {
            statusEl.className = 'connected';
            statusEl.innerHTML = `
                <strong>Connected</strong><br>
                @${data.user?.username || 'user'}
            `;
        } else {
            statusEl.className = 'disconnected';
            statusEl.innerHTML = `
                <strong>Not Connected</strong><br>
                <a href="#" onclick="openXSetup()">Connect X Account</a>
            `;
        }
    } catch (error) {
        statusEl.className = 'disconnected';
        statusEl.innerHTML = `
            <strong>Connection Error</strong><br>
            <a href="#" onclick="openXSetup()">Connect X Account</a>
        `;
    }
}

// Open X API Setup Modal
function openXSetup() {
    const modal = document.getElementById('modal');
    const content = document.getElementById('modal-content');

    content.innerHTML = `
        <div class="modal-header">
            <h2>Connect X Account</h2>
            <button class="btn btn-icon" onclick="closeModal()">✕</button>
        </div>
        <div class="x-setup-container">
            <p class="setup-intro">
                To sync your X bookmarks, you need API credentials from the X Developer Portal.
            </p>

            <a href="https://developer.x.com/en/portal/projects-and-apps" target="_blank" class="developer-portal-link">
                <span class="link-icon">🔗</span>
                Open X Developer Portal
                <span class="external-icon">↗</span>
            </a>

            <div class="api-keys-section">
                <h3>Required API Keys</h3>
                <p class="section-hint">You'll need to create a project and app in the Developer Portal to get these keys.</p>

                <div class="api-key-item">
                    <div class="api-key-header">
                        <span class="api-key-number">1</span>
                        <div class="api-key-info">
                            <div class="api-key-name">Client ID</div>
                            <div class="api-key-description">Found in your app's "Keys and tokens" section under OAuth 2.0</div>
                        </div>
                    </div>
                    <div class="input-with-toggle">
                        <input type="text" id="setup-client-id" placeholder="Enter Client ID">
                    </div>
                </div>

                <div class="api-key-item">
                    <div class="api-key-header">
                        <span class="api-key-number">2</span>
                        <div class="api-key-info">
                            <div class="api-key-name">Client Secret</div>
                            <div class="api-key-description">Generated alongside Client ID in OAuth 2.0 settings</div>
                        </div>
                    </div>
                    <div class="input-with-toggle">
                        <input type="password" id="setup-client-secret" placeholder="Enter Client Secret">
                        <button type="button" class="toggle-visibility" onclick="toggleVisibility('setup-client-secret')">Show</button>
                    </div>
                </div>

                <div class="api-key-item">
                    <div class="api-key-header">
                        <span class="api-key-number">3</span>
                        <div class="api-key-info">
                            <div class="api-key-name">Bearer Token</div>
                            <div class="api-key-description">Found in "Keys and tokens" → "Bearer Token"</div>
                        </div>
                    </div>
                    <div class="input-with-toggle">
                        <input type="password" id="setup-bearer-token" placeholder="Enter Bearer Token">
                        <button type="button" class="toggle-visibility" onclick="toggleVisibility('setup-bearer-token')">Show</button>
                    </div>
                </div>

                <div class="api-key-item">
                    <div class="api-key-header">
                        <span class="api-key-number">4</span>
                        <div class="api-key-info">
                            <div class="api-key-name">Access Token</div>
                            <div class="api-key-description">Generate in "Keys and tokens" → "Authentication Tokens" with Read permissions</div>
                        </div>
                    </div>
                    <div class="input-with-toggle">
                        <input type="password" id="setup-access-token" placeholder="Enter Access Token">
                        <button type="button" class="toggle-visibility" onclick="toggleVisibility('setup-access-token')">Show</button>
                    </div>
                </div>
            </div>

            <div class="setup-actions">
                <button class="btn btn-secondary" onclick="testXSetupConnection()">
                    Test Connection
                </button>
                <button class="btn btn-primary" onclick="saveXSetup()">
                    Save & Connect
                </button>
            </div>
            <div class="connection-test-result" id="setup-test-result"></div>
        </div>
    `;

    modal.style.display = 'flex';
    loadExistingXSettings();
}

// Load existing X settings into setup form
async function loadExistingXSettings() {
    try {
        const data = await api('/settings');
        const settings = data.settings;

        if (settings.X_CLIENT_ID?.has_value) {
            document.getElementById('setup-client-id').placeholder = settings.X_CLIENT_ID.masked;
        }
        if (settings.X_CLIENT_SECRET?.has_value) {
            document.getElementById('setup-client-secret').placeholder = settings.X_CLIENT_SECRET.masked;
        }
        if (settings.X_BEARER_TOKEN?.has_value) {
            document.getElementById('setup-bearer-token').placeholder = settings.X_BEARER_TOKEN.masked;
        }
        if (settings.X_ACCESS_TOKEN?.has_value) {
            document.getElementById('setup-access-token').placeholder = settings.X_ACCESS_TOKEN.masked;
        }
    } catch (error) {
        console.error('Failed to load existing settings:', error);
    }
}

// Test X connection from setup modal
async function testXSetupConnection() {
    const resultEl = document.getElementById('setup-test-result');
    const bearerToken = document.getElementById('setup-bearer-token').value.trim();

    resultEl.className = 'connection-test-result';
    resultEl.textContent = 'Testing connection...';

    try {
        const body = bearerToken ? { X_BEARER_TOKEN: bearerToken } : {};
        const result = await api('/settings/test/x', {
            method: 'POST',
            body: JSON.stringify(body)
        });

        if (result.success) {
            resultEl.className = 'connection-test-result success';
            resultEl.innerHTML = `<span class="status-icon">✓</span> Connected as @${result.username}`;
        } else {
            resultEl.className = 'connection-test-result error';
            resultEl.innerHTML = `<span class="status-icon">✗</span> ${result.error}`;
        }
    } catch (error) {
        resultEl.className = 'connection-test-result error';
        resultEl.innerHTML = `<span class="status-icon">✗</span> ${error.message}`;
    }
}

// Save X setup credentials
async function saveXSetup() {
    const clientId = document.getElementById('setup-client-id').value.trim();
    const clientSecret = document.getElementById('setup-client-secret').value.trim();
    const bearerToken = document.getElementById('setup-bearer-token').value.trim();
    const accessToken = document.getElementById('setup-access-token').value.trim();

    const updates = {};
    if (clientId) updates.X_CLIENT_ID = clientId;
    if (clientSecret) updates.X_CLIENT_SECRET = clientSecret;
    if (bearerToken) updates.X_BEARER_TOKEN = bearerToken;
    if (accessToken) updates.X_ACCESS_TOKEN = accessToken;

    if (Object.keys(updates).length === 0) {
        showToast('Please enter at least one API key', 'info');
        return;
    }

    try {
        await api('/settings', {
            method: 'PATCH',
            body: JSON.stringify(updates)
        });
        showToast('X API credentials saved successfully', 'success');
        closeModal();
        checkAuthStatus();
    } catch (error) {
        showToast('Failed to save: ' + error.message, 'error');
    }
}

// Start OAuth flow
async function startAuth() {
    try {
        const data = await api('/auth/login');
        window.open(data.auth_url, '_blank');
        showToast('Complete authorization in the new window', 'info');
    } catch (error) {
        showToast('Failed to start authentication', 'error');
    }
}

// Filter by category
function filterByCategory(category) {
    state.currentCategory = category;
    document.getElementById('section-title').textContent =
        category === 'all' ? 'All Bookmarks' : formatCategoryName(category);
    loadBookmarks(category);
    renderCategories();
    updateActiveFilters();
}

// Handle search
function handleSearch(event) {
    if (event.key === 'Enter') {
        performSearch();
    }
}

// Perform search
async function performSearch() {
    const query = document.getElementById('search-input').value.trim();
    if (!query) {
        loadBookmarks(state.currentCategory);
        return;
    }

    state.searchQuery = query;
    setLoading(true);

    try {
        const data = await api(`/bookmarks/search?q=${encodeURIComponent(query)}`);
        state.bookmarks = data.results;
        renderBookmarks();
        updateTotalCount();
        updateActiveFilters();
    } catch (error) {
        showToast('Search failed', 'error');
    } finally {
        setLoading(false);
    }
}

// Smart (AI) search
async function smartSearch() {
    const query = document.getElementById('search-input').value.trim();
    if (!query) {
        showToast('Enter a search query first', 'info');
        return;
    }

    setLoading(true);
    showToast('Running AI-powered search...', 'info');

    try {
        const data = await api('/bookmarks/smart-search', {
            method: 'POST',
            body: JSON.stringify({ query })
        });
        state.bookmarks = data.results;
        renderBookmarks();
        updateTotalCount();
        showToast(`Found ${data.count} relevant bookmarks`, 'success');
    } catch (error) {
        showToast('Smart search failed', 'error');
    } finally {
        setLoading(false);
    }
}

// Update active filters display
function updateActiveFilters() {
    const container = document.getElementById('active-filters');
    let html = '';

    if (state.currentCategory !== 'all') {
        html += `
            <span class="filter-pill">
                ${formatCategoryName(state.currentCategory)}
                <button onclick="filterByCategory('all')">×</button>
            </span>
        `;
    }

    if (state.searchQuery) {
        html += `
            <span class="filter-pill">
                Search: ${state.searchQuery}
                <button onclick="clearSearch()">×</button>
            </span>
        `;
    }

    container.innerHTML = html;
}

// Clear search
function clearSearch() {
    state.searchQuery = '';
    document.getElementById('search-input').value = '';
    loadBookmarks(state.currentCategory);
    updateActiveFilters();
}

// Set view mode
function setView(view) {
    state.currentView = view;
    document.querySelectorAll('.view-toggles .btn-icon').forEach(btn =>
        btn.classList.remove('active')
    );
    event.target.closest('.btn-icon').classList.add('active');
    renderBookmarks();
}

// Open bookmark detail
async function openBookmarkDetail(bookmarkId) {
    const panel = document.getElementById('detail-panel');
    const content = document.getElementById('detail-content');

    try {
        const bookmark = await api(`/bookmarks/${bookmarkId}`);

        content.innerHTML = `
            <div class="detail-section">
                <h4>Tweet</h4>
                <p>${escapeHtml(bookmark.text)}</p>
                <a class="url-link" href="${bookmark.tweet_url}" target="_blank">
                    Open on X →
                </a>
            </div>

            <div class="detail-section">
                <h4>Author</h4>
                <p><strong>${escapeHtml(bookmark.author_name || 'Unknown')}</strong></p>
                <p>@${escapeHtml(bookmark.author_username || 'unknown')}</p>
            </div>

            <div class="detail-section">
                <h4>Category</h4>
                <select class="category-select" onchange="updateBookmarkCategory('${bookmarkId}', this.value)">
                    ${state.categories.map(cat => `
                        <option value="${cat.name}" ${cat.name === bookmark.category ? 'selected' : ''}>
                            ${formatCategoryName(cat.name)}
                        </option>
                    `).join('')}
                </select>
            </div>

            <div class="detail-section">
                <h4>AI Summary</h4>
                <p>${escapeHtml(bookmark.ai_summary || 'Not yet processed')}</p>
            </div>

            <div class="detail-section">
                <h4>Tags</h4>
                <div class="bookmark-meta">
                    ${(bookmark.tags || []).map(tag =>
                        `<span class="tag">${escapeHtml(tag)}</span>`
                    ).join('') || '<span class="text-muted">No tags</span>'}
                </div>
            </div>

            ${bookmark.urls && bookmark.urls.length > 0 ? `
                <div class="detail-section">
                    <h4>URLs in Tweet</h4>
                    ${bookmark.urls.map(url => `
                        <a class="url-link" href="${url.url || url}" target="_blank">
                            ${escapeHtml(url.display_url || url.url || url)} →
                        </a><br>
                    `).join('')}
                </div>
            ` : ''}

            ${bookmark.research && bookmark.research.length > 0 ? `
                <div class="detail-section">
                    <h4>Research</h4>
                    ${bookmark.research.map(r => `
                        <div class="research-card">
                            <h5>${escapeHtml(r.company_name || 'Unknown')}</h5>
                            <p class="description">${escapeHtml(r.description || 'No description')}</p>
                            ${r.pricing ? `<span class="pricing">${escapeHtml(r.pricing)}</span>` : ''}
                            ${r.key_features ? `
                                <h6 style="margin-top: 0.5rem; font-size: 0.75rem;">Key Features:</h6>
                                <ul>
                                    ${JSON.parse(r.key_features || '[]').map(f =>
                                        `<li>${escapeHtml(f)}</li>`
                                    ).join('')}
                                </ul>
                            ` : ''}
                            ${r.ai_analysis ? `
                                <p style="margin-top: 0.5rem; font-style: italic; color: var(--text-muted);">
                                    ${escapeHtml(r.ai_analysis)}
                                </p>
                            ` : ''}
                        </div>
                    `).join('')}
                </div>
            ` : bookmark.urls && bookmark.urls.length > 0 ? `
                <div class="detail-section">
                    <button class="btn btn-primary" onclick="triggerResearch('${bookmarkId}')">
                        🔍 Research URLs
                    </button>
                </div>
            ` : ''}

            <div class="detail-section">
                <h4>Notes</h4>
                <textarea class="notes-textarea"
                          placeholder="Add your notes..."
                          onblur="updateBookmarkNotes('${bookmarkId}', this.value)"
                >${escapeHtml(bookmark.manual_notes || '')}</textarea>
            </div>

            <div class="detail-section">
                <h4>Metadata</h4>
                <p><strong>Bookmarked:</strong> ${formatDate(bookmark.bookmarked_at)}</p>
                <p><strong>Created:</strong> ${formatDate(bookmark.created_at)}</p>
                <p><strong>Status:</strong> ${bookmark.is_processed ? 'Processed' : 'Pending'}</p>
            </div>
        `;

        panel.classList.add('open');
    } catch (error) {
        showToast('Failed to load bookmark details', 'error');
    }
}

// Close detail panel
function closeDetailPanel() {
    document.getElementById('detail-panel').classList.remove('open');
}

// Update bookmark category
async function updateBookmarkCategory(bookmarkId, category) {
    try {
        await api(`/bookmarks/${bookmarkId}`, {
            method: 'PATCH',
            body: JSON.stringify({ category })
        });
        showToast('Category updated', 'success');
        loadBookmarks(state.currentCategory);
        loadCategories();
    } catch (error) {
        showToast('Failed to update category', 'error');
    }
}

// Update bookmark notes
async function updateBookmarkNotes(bookmarkId, notes) {
    try {
        await api(`/bookmarks/${bookmarkId}`, {
            method: 'PATCH',
            body: JSON.stringify({ manual_notes: notes })
        });
        showToast('Notes saved', 'success');
    } catch (error) {
        showToast('Failed to save notes', 'error');
    }
}

// Trigger research for a bookmark
async function triggerResearch(bookmarkId) {
    try {
        await api(`/bookmarks/${bookmarkId}/research`, { method: 'POST' });
        showToast('Research started. Refresh in a moment to see results.', 'info');
    } catch (error) {
        showToast(error.message || 'Failed to start research', 'error');
    }
}

// Open tweet in new tab
function openTweet(url) {
    window.open(url, '_blank');
}

// Sync bookmarks from X
async function syncBookmarks() {
    try {
        await api('/bookmarks/sync', { method: 'POST' });
        showToast('Sync started! This may take a moment...', 'info');
        setTimeout(() => {
            loadBookmarks();
            loadStats();
        }, 5000);
    } catch (error) {
        showToast('Failed to start sync. Check your X API credentials.', 'error');
    }
}

// Process bookmarks with AI
async function processBookmarks() {
    try {
        await api('/bookmarks/process', { method: 'POST' });
        showToast('AI categorization started! Refresh in a moment...', 'info');
        setTimeout(() => {
            loadBookmarks();
            loadStats();
            loadCategories();
        }, 10000);
    } catch (error) {
        showToast('Failed to start processing. Check your OpenAI API key.', 'error');
    }
}

// Research all bookmarks
async function researchAll() {
    try {
        await api('/bookmarks/research-all', { method: 'POST' });
        showToast('Research started for bookmarks with URLs...', 'info');
    } catch (error) {
        showToast('Failed to start research', 'error');
    }
}

// Utility: Escape HTML
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Utility: Format date
function formatDate(dateStr) {
    if (!dateStr) return 'Unknown';
    try {
        const date = new Date(dateStr);
        return date.toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric'
        });
    } catch {
        return dateStr;
    }
}

// Connection state
let connectionState = {
    x: { configured: false, connected: false, username: null },
    openai: { configured: false, connected: false }
};

// Open Connections Modal
async function openSettingsModal() {
    const modal = document.getElementById('modal');
    const content = document.getElementById('modal-content');

    content.innerHTML = `
        <div class="modal-header">
            <h2>Connections</h2>
            <button class="btn btn-icon" onclick="closeModal()">✕</button>
        </div>
        <div class="connections-list">
            <!-- X Connection Card -->
            <div class="connection-card" id="x-connection-card">
                <div class="connection-header">
                    <div class="connection-info">
                        <span class="connection-icon">𝕏</span>
                        <div>
                            <div class="connection-name">X Account</div>
                            <div class="connection-status" id="x-status">Checking...</div>
                        </div>
                    </div>
                    <button class="btn btn-secondary btn-sm" onclick="toggleConnectionForm('x')" id="x-toggle-btn">
                        Configure
                    </button>
                </div>
                <div class="connection-form" id="x-form" style="display: none;">
                    <p class="connection-help">
                        To connect your X account, you need API credentials from the
                        <a href="https://developer.x.com/en/portal/projects-and-apps" target="_blank">X Developer Portal</a>.
                    </p>
                    <details class="setup-guide">
                        <summary>Setup instructions</summary>
                        <ol>
                            <li>Go to the <a href="https://developer.x.com/en/portal/projects-and-apps" target="_blank">X Developer Portal</a></li>
                            <li>Create a new project and app</li>
                            <li>In your app settings, generate a Bearer Token</li>
                            <li>Copy and paste it below</li>
                        </ol>
                    </details>
                    <div class="form-field">
                        <label>Bearer Token <span class="required">*</span></label>
                        <div class="input-with-toggle">
                            <input type="password" id="x-bearer-token" placeholder="Enter your Bearer Token">
                            <button type="button" class="toggle-visibility" onclick="toggleVisibility('x-bearer-token')">Show</button>
                        </div>
                        <span class="field-hint">Required for syncing bookmarks</span>
                    </div>
                    <details class="advanced-settings">
                        <summary>OAuth credentials (optional)</summary>
                        <p class="connection-help">Only needed if you want to use OAuth login flow.</p>
                        <div class="form-field">
                            <label>Client ID</label>
                            <div class="input-with-toggle">
                                <input type="text" id="x-client-id" placeholder="Enter Client ID">
                            </div>
                        </div>
                        <div class="form-field">
                            <label>Client Secret</label>
                            <div class="input-with-toggle">
                                <input type="password" id="x-client-secret" placeholder="Enter Client Secret">
                                <button type="button" class="toggle-visibility" onclick="toggleVisibility('x-client-secret')">Show</button>
                            </div>
                        </div>
                    </details>
                    <div class="connection-actions">
                        <button class="btn btn-secondary" onclick="testXConnection()">
                            <span id="x-test-icon">Test Connection</span>
                        </button>
                        <button class="btn btn-primary" onclick="saveXSettings()">Save</button>
                    </div>
                    <div class="connection-test-result" id="x-test-result"></div>
                </div>
            </div>

            <!-- OpenAI Connection Card -->
            <div class="connection-card" id="openai-connection-card">
                <div class="connection-header">
                    <div class="connection-info">
                        <span class="connection-icon">◇</span>
                        <div>
                            <div class="connection-name">OpenAI</div>
                            <div class="connection-status" id="openai-status">Checking...</div>
                        </div>
                    </div>
                    <button class="btn btn-secondary btn-sm" onclick="toggleConnectionForm('openai')" id="openai-toggle-btn">
                        Configure
                    </button>
                </div>
                <div class="connection-form" id="openai-form" style="display: none;">
                    <p class="connection-help">
                        Required for AI-powered categorization. Get your API key from
                        <a href="https://platform.openai.com/api-keys" target="_blank">OpenAI</a>.
                    </p>
                    <div class="form-field">
                        <label>API Key</label>
                        <div class="input-with-toggle">
                            <input type="password" id="openai-api-key" placeholder="sk-...">
                            <button type="button" class="toggle-visibility" onclick="toggleVisibility('openai-api-key')">Show</button>
                        </div>
                    </div>
                    <div class="connection-actions">
                        <button class="btn btn-secondary" onclick="testOpenAIConnection()">
                            <span id="openai-test-icon">Test Connection</span>
                        </button>
                        <button class="btn btn-primary" onclick="saveOpenAISettings()">Save</button>
                    </div>
                    <div class="connection-test-result" id="openai-test-result"></div>
                </div>
            </div>
        </div>
    `;

    modal.style.display = 'flex';
    await loadConnectionStatus();
}

async function loadConnectionStatus() {
    try {
        const data = await api('/settings');
        const settings = data.settings;

        // Update X status
        const xStatus = document.getElementById('x-status');
        const xCard = document.getElementById('x-connection-card');
        const xToggle = document.getElementById('x-toggle-btn');

        if (data.x_configured) {
            xStatus.textContent = 'Configured';
            xStatus.className = 'connection-status configured';
            xCard.classList.add('configured');
            xToggle.textContent = 'Edit';

            // Set placeholder with masked value
            if (settings.X_BEARER_TOKEN?.has_value) {
                document.getElementById('x-bearer-token').placeholder = settings.X_BEARER_TOKEN.masked;
            }
            if (settings.X_CLIENT_ID?.has_value) {
                document.getElementById('x-client-id').placeholder = settings.X_CLIENT_ID.masked;
            }
            if (settings.X_CLIENT_SECRET?.has_value) {
                document.getElementById('x-client-secret').placeholder = settings.X_CLIENT_SECRET.masked;
            }
        } else {
            xStatus.textContent = 'Not configured';
            xStatus.className = 'connection-status not-configured';
            xToggle.textContent = 'Configure';
        }

        // Update OpenAI status
        const openaiStatus = document.getElementById('openai-status');
        const openaiCard = document.getElementById('openai-connection-card');
        const openaiToggle = document.getElementById('openai-toggle-btn');

        if (data.openai_configured) {
            openaiStatus.textContent = 'Configured';
            openaiStatus.className = 'connection-status configured';
            openaiCard.classList.add('configured');
            openaiToggle.textContent = 'Edit';

            if (settings.OPENAI_API_KEY?.has_value) {
                document.getElementById('openai-api-key').placeholder = settings.OPENAI_API_KEY.masked;
            }
        } else {
            openaiStatus.textContent = 'Not configured';
            openaiStatus.className = 'connection-status not-configured';
            openaiToggle.textContent = 'Configure';
        }

    } catch (error) {
        console.error('Failed to load connection status:', error);
    }
}

function toggleConnectionForm(type) {
    const form = document.getElementById(`${type}-form`);
    const isVisible = form.style.display !== 'none';
    form.style.display = isVisible ? 'none' : 'block';
}

function toggleVisibility(inputId) {
    const input = document.getElementById(inputId);
    const button = input.nextElementSibling;
    if (input.type === 'password') {
        input.type = 'text';
        button.textContent = 'Hide';
    } else {
        input.type = 'password';
        button.textContent = 'Show';
    }
}

async function testXConnection() {
    const resultEl = document.getElementById('x-test-result');
    const btnIcon = document.getElementById('x-test-icon');
    const bearerToken = document.getElementById('x-bearer-token').value.trim();

    btnIcon.textContent = 'Testing...';
    resultEl.className = 'connection-test-result';
    resultEl.textContent = '';

    try {
        const body = bearerToken ? { X_BEARER_TOKEN: bearerToken } : {};
        const result = await api('/settings/test/x', {
            method: 'POST',
            body: JSON.stringify(body)
        });

        if (result.success) {
            resultEl.className = 'connection-test-result success';
            resultEl.innerHTML = `<span class="status-icon">✓</span> Connected as @${result.username}`;
        } else {
            resultEl.className = 'connection-test-result error';
            resultEl.innerHTML = `<span class="status-icon">✗</span> ${result.error}`;
        }
    } catch (error) {
        resultEl.className = 'connection-test-result error';
        resultEl.innerHTML = `<span class="status-icon">✗</span> ${error.message}`;
    }

    btnIcon.textContent = 'Test Connection';
}

async function testOpenAIConnection() {
    const resultEl = document.getElementById('openai-test-result');
    const btnIcon = document.getElementById('openai-test-icon');
    const apiKey = document.getElementById('openai-api-key').value.trim();

    btnIcon.textContent = 'Testing...';
    resultEl.className = 'connection-test-result';
    resultEl.textContent = '';

    try {
        const body = apiKey ? { OPENAI_API_KEY: apiKey } : {};
        const result = await api('/settings/test/openai', {
            method: 'POST',
            body: JSON.stringify(body)
        });

        if (result.success) {
            resultEl.className = 'connection-test-result success';
            resultEl.innerHTML = `<span class="status-icon">✓</span> Connected to OpenAI`;
        } else {
            resultEl.className = 'connection-test-result error';
            resultEl.innerHTML = `<span class="status-icon">✗</span> ${result.error}`;
        }
    } catch (error) {
        resultEl.className = 'connection-test-result error';
        resultEl.innerHTML = `<span class="status-icon">✗</span> ${error.message}`;
    }

    btnIcon.textContent = 'Test Connection';
}

async function saveXSettings() {
    const bearerToken = document.getElementById('x-bearer-token').value.trim();
    const clientId = document.getElementById('x-client-id').value.trim();
    const clientSecret = document.getElementById('x-client-secret').value.trim();

    const updates = {};
    if (bearerToken) updates.X_BEARER_TOKEN = bearerToken;
    if (clientId) updates.X_CLIENT_ID = clientId;
    if (clientSecret) updates.X_CLIENT_SECRET = clientSecret;

    if (Object.keys(updates).length === 0) {
        showToast('Enter at least a Bearer Token', 'info');
        return;
    }

    try {
        await api('/settings', {
            method: 'PATCH',
            body: JSON.stringify(updates)
        });
        showToast('X credentials saved', 'success');
        await loadConnectionStatus();
        checkAuthStatus();
    } catch (error) {
        showToast('Failed to save: ' + error.message, 'error');
    }
}

async function saveOpenAISettings() {
    const apiKey = document.getElementById('openai-api-key').value.trim();

    if (!apiKey) {
        showToast('Enter an API key', 'info');
        return;
    }

    try {
        await api('/settings', {
            method: 'PATCH',
            body: JSON.stringify({ OPENAI_API_KEY: apiKey })
        });
        showToast('OpenAI key saved', 'success');
        await loadConnectionStatus();
    } catch (error) {
        showToast('Failed to save: ' + error.message, 'error');
    }
}

function closeModal() {
    document.getElementById('modal').style.display = 'none';
}

// Initialize on load
document.addEventListener('DOMContentLoaded', init);
