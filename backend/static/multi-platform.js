const MULTI_LABEL = { gog: 'GOG', steam: 'STEAM', ps3: 'PS3', ps4: 'PS4', ps5: 'PS5', switch: 'SWITCH' };
const multiState = { groups: [], query: '', filter: 'all' };

function multiEscape(value) {
  const node = document.createElement('div');
  node.textContent = value ?? '';
  return node.innerHTML;
}

function shelfUrl(game) {
  const base = game.platform === 'gog' ? '/' : `/${game.platform}`;
  return `${base}?game=${game.id}`;
}

function matchesMultiFilter(group) {
  const platforms = new Set(group.platforms);
  if (multiState.filter === 'three') return platforms.size >= 3;
  if (multiState.filter === 'steam-gog') return platforms.has('steam') && platforms.has('gog');
  if (multiState.filter === 'pc-console') {
    return (platforms.has('steam') || platforms.has('gog')) &&
      (platforms.has('ps3') || platforms.has('ps4') || platforms.has('ps5') || platforms.has('switch'));
  }
  return true;
}

function renderMultiPlatform() {
  const query = multiState.query.trim().toLowerCase();
  const groups = multiState.groups.filter(group =>
    (!query || group.title.toLowerCase().includes(query) || group.games.some(game => game.title.toLowerCase().includes(query))) &&
    matchesMultiFilter(group)
  );
  const grid = document.getElementById('multiGrid');
  document.getElementById('multiEmpty').style.display = groups.length ? 'none' : 'block';
  grid.innerHTML = groups.map(group => {
    const cover = group.cover_url ? `${group.cover_url}?multi=1` : '';
    return `<article class="card multi-platform-card">
      <div class="cover">
        <div class="cover-art" ${cover ? `style="background-image:url('${multiEscape(cover)}')"` : ''}></div>
      </div>
      <div class="card-body">
        <div class="card-title" title="${multiEscape(group.title)}">${multiEscape(group.title)}</div>
        <div class="platform-badges">${group.platforms.map(platform =>
          `<span class="platform-badge platform-${multiEscape(platform)}">${MULTI_LABEL[platform] || platform.toUpperCase()}</span>`
        ).join('')}</div>
        <div class="multi-platform-versions">${group.games.map(game =>
          `<a class="multi-platform-version" href="${shelfUrl(game)}">
            <strong>${MULTI_LABEL[game.platform] || game.platform.toUpperCase()}</strong>
            <span>${multiEscape(game.title)} · ${multiEscape(game.size_human)}</span>
          </a>`
        ).join('')}</div>
      </div>
    </article>`;
  }).join('');
  document.getElementById('multiStats').innerHTML = `<span><b>${groups.length}</b> matching games</span>`;
}

async function loadMultiPlatform() {
  const response = await fetch('/api/multi-platform');
  const data = await response.json();
  multiState.groups = data.groups || [];
  renderMultiPlatform();
}

document.getElementById('multiSearch').addEventListener('input', event => {
  multiState.query = event.target.value;
  renderMultiPlatform();
});
document.getElementById('multiFilter').addEventListener('change', event => {
  multiState.filter = event.target.value;
  renderMultiPlatform();
});
loadMultiPlatform();
