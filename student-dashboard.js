const currentUser = JSON.parse(localStorage.getItem('currentUser'));

if (!currentUser) {
  window.location.href = 'login.html';
}

const rankProgress = {
  'faixa branca': 28,
  'faixa azul': 52,
  'faixa roxa': 74,
  'faixa marro': 86,
  'faixa preta': 96
};

const progressValue = rankProgress[currentUser?.rango?.toLowerCase()] || 40;
const displayName = currentUser?.nombre || 'Estudiante';
const rankLabel = currentUser?.rango || 'Sin rango';
const paymentLabel = currentUser?.metodo_pago ? currentUser.metodo_pago.charAt(0).toUpperCase() + currentUser.metodo_pago.slice(1) : 'Tarjeta';

const studentName = document.getElementById('student-name');
const studentMeta = document.getElementById('student-meta');
const dashboardTitle = document.getElementById('dashboard-title');
const studentRank = document.getElementById('student-rank');
const heroRankBadge = document.getElementById('hero-rank-badge');
const progressPercent = document.getElementById('progress-percent');
const progressBar = document.getElementById('progress-bar');
const paymentMethod = document.getElementById('payment-method');
const accountStatus = document.getElementById('account-status');
const lastSession = document.getElementById('last-session');
const logoutBtn = document.getElementById('logout-btn');
const forumMessage = document.getElementById('forum-message');
const publishForumBtn = document.getElementById('publish-forum-btn');
const forumPostList = document.getElementById('forum-post-list');
const forumFilterChips = document.getElementById('forum-filter-chips');
const notificationToggle = document.getElementById('notification-toggle');
const notificationPanel = document.getElementById('notification-panel');
const notificationList = document.getElementById('notification-list');
const notificationBadge = document.getElementById('notification-badge');
const markAllReadBtn = document.getElementById('mark-all-read-btn');

let activeHashtag = '';

if (studentName) studentName.textContent = displayName;
if (studentMeta) studentMeta.textContent = `${rankLabel} • ${paymentLabel}`;
if (dashboardTitle) dashboardTitle.textContent = `Hola, ${displayName.split(' ')[0]}`;
if (studentRank) studentRank.textContent = rankLabel;
if (heroRankBadge) heroRankBadge.textContent = rankLabel;
if (progressPercent) progressPercent.textContent = `${progressValue}%`;
if (progressBar) progressBar.style.width = `${progressValue}%`;
if (paymentMethod) paymentMethod.textContent = paymentLabel;
if (accountStatus) accountStatus.textContent = currentUser?.estado === 'pendiente' ? 'Pendiente' : 'Activo';
if (lastSession) lastSession.textContent = 'Hoy';

function formatRelativeTime(timestamp) {
  if (!timestamp) return 'justo ahora';

  const now = new Date();
  const date = new Date(timestamp);
  const diffMs = now - date;
  const diffMinutes = Math.floor(diffMs / (1000 * 60));

  if (diffMinutes < 1) return 'justo ahora';
  if (diffMinutes < 60) return `hace ${diffMinutes} min`;

  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `hace ${diffHours}h`;

  const diffDays = Math.floor(diffHours / 24);
  return `hace ${diffDays}d`;
}

function sanitizeHandle(name) {
  return `@${(name || 'usuario')
    .trim()
    .replace(/\s+/g, ' ')}`;
}

function renderFilterChips(posts) {
  if (!forumFilterChips) return;

  const hashtags = [...new Set(posts.flatMap((post) => Array.isArray(post.hashtags) ? post.hashtags : []).map((tag) => tag.toLowerCase()))];
  forumFilterChips.innerHTML = '';

  const allChip = document.createElement('button');
  allChip.type = 'button';
  allChip.className = `forum-filter-chip ${!activeHashtag ? 'active' : ''}`;
  allChip.textContent = 'Todos';
  allChip.dataset.hashtag = '';
  forumFilterChips.appendChild(allChip);

  hashtags.forEach((hashtag) => {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = `forum-filter-chip ${activeHashtag === hashtag ? 'active' : ''}`;
    chip.textContent = `#${hashtag}`;
    chip.dataset.hashtag = hashtag;
    forumFilterChips.appendChild(chip);
  });
}

function renderForumPosts(posts) {
  if (!forumPostList) return;

  forumPostList.innerHTML = '';

  renderFilterChips(posts);

  if (!posts.length) {
    const emptyState = document.createElement('div');
    emptyState.className = 'forum-empty-state';
    emptyState.textContent = 'Aún no hay publicaciones. Sé el primero en compartir una duda.';
    forumPostList.appendChild(emptyState);
    return;
  }

  posts.forEach((post) => {
    const article = document.createElement('article');
    article.className = 'forum-post';
    article.dataset.postId = post.id;

    const meta = document.createElement('div');
    meta.className = 'forum-post-meta';

    const author = document.createElement('span');
    author.className = 'forum-author';
    author.textContent = sanitizeHandle(post.author_name);

    const time = document.createElement('span');
    time.className = 'forum-time';
    time.textContent = formatRelativeTime(post.created_at);

    meta.append(author, time);

    const title = document.createElement('h4');
    title.textContent = post.message.split('\n')[0].slice(0, 120) || 'Publicación del foro';

    const content = document.createElement('p');
    content.textContent = post.message;

    const footer = document.createElement('div');
    footer.className = 'forum-post-footer';

    const tags = document.createElement('div');
    tags.className = 'forum-tag-list';

    const hashtagList = Array.isArray(post.hashtags) ? post.hashtags : [];
    hashtagList.forEach((hashtag) => {
      const tag = document.createElement('button');
      tag.type = 'button';
      tag.className = 'forum-tag';
      tag.textContent = `#${hashtag}`;
      tag.dataset.hashtag = hashtag.toLowerCase();
      tag.addEventListener('click', () => {
        activeHashtag = hashtag.toLowerCase();
        loadForumPosts();
      });
      tags.appendChild(tag);
    });

    if (!hashtagList.length) {
      const tag = document.createElement('span');
      tag.className = 'forum-tag';
      tag.textContent = '#comunidad';
      tags.appendChild(tag);
    }

    const stat = document.createElement('span');
    stat.className = 'forum-stat';
    stat.textContent = `${post.replies_count || 0} respuestas • ${post.likes_count || 0} likes`;

    footer.append(tags, stat);

    const actions = document.createElement('div');
    actions.className = 'forum-post-actions';

    const likeBtn = document.createElement('button');
    likeBtn.type = 'button';
    likeBtn.className = `ghost-btn small-btn ${post.liked ? 'active' : ''}`;
    likeBtn.dataset.action = 'like';
    likeBtn.dataset.postId = post.id;
    likeBtn.textContent = `❤️ ${post.likes_count || 0}`;

    const replyBtn = document.createElement('button');
    replyBtn.type = 'button';
    replyBtn.className = 'ghost-btn small-btn';
    replyBtn.dataset.action = 'reply-toggle';
    replyBtn.dataset.postId = post.id;
    replyBtn.textContent = `💬 Responder (${post.replies_count || 0})`;

    actions.append(likeBtn, replyBtn);

    const replyBox = document.createElement('div');
    replyBox.className = 'forum-reply-box hidden';
    replyBox.id = `reply-box-${post.id}`;

    const replyInput = document.createElement('textarea');
    replyInput.className = 'forum-reply-input';
    replyInput.placeholder = 'Escribe una respuesta a esta publicación';

    const replyActions = document.createElement('div');
    replyActions.className = 'forum-post-actions';

    const submitReplyBtn = document.createElement('button');
    submitReplyBtn.type = 'button';
    submitReplyBtn.className = 'ghost-btn small-btn';
    submitReplyBtn.dataset.action = 'submit-reply';
    submitReplyBtn.dataset.postId = post.id;
    submitReplyBtn.textContent = 'Enviar respuesta';

    const cancelReplyBtn = document.createElement('button');
    cancelReplyBtn.type = 'button';
    cancelReplyBtn.className = 'ghost-btn small-btn';
    cancelReplyBtn.dataset.action = 'cancel-reply';
    cancelReplyBtn.dataset.postId = post.id;
    cancelReplyBtn.textContent = 'Cancelar';

    replyActions.append(submitReplyBtn, cancelReplyBtn);
    replyBox.append(replyInput, replyActions);

    const replyList = document.createElement('div');
    replyList.className = 'forum-reply-list';

    (post.replies || []).forEach((reply) => {
      const replyItem = document.createElement('div');
      replyItem.className = 'forum-reply-item';

      const replyMeta = document.createElement('div');
      replyMeta.className = 'forum-reply-meta';

      const replyAuthor = document.createElement('span');
      replyAuthor.textContent = sanitizeHandle(reply.author_name);

      const replyTime = document.createElement('span');
      replyTime.textContent = formatRelativeTime(reply.created_at);

      replyMeta.append(replyAuthor, replyTime);

      const replyContent = document.createElement('p');
      replyContent.className = 'forum-reply-content';
      replyContent.textContent = reply.message;

      replyItem.append(replyMeta, replyContent);
      replyList.appendChild(replyItem);
    });

    article.append(meta, title, content, footer, actions, replyBox, replyList);
    forumPostList.appendChild(article);
  });
}

async function loadForumPosts() {
  try {
    const params = new URLSearchParams();
    if (activeHashtag) params.set('hashtag', activeHashtag);
    params.set('user_id', currentUser?.id);

    const response = await fetch(`/api/forum/posts?${params.toString()}`);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'No se pudieron cargar las publicaciones');
    }

    renderForumPosts(data.posts || []);
  } catch (error) {
    if (forumPostList) {
      forumPostList.innerHTML = `<div class="forum-empty-state">${error.message}</div>`;
    }
  }
}

async function publishForumPost() {
  if (!forumMessage || !publishForumBtn) return;

  const message = forumMessage.value.trim();
  if (!message) return;

  publishForumBtn.disabled = true;

  try {
    const response = await fetch('/api/forum/posts', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        user_id: currentUser?.id,
        message
      })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'No se pudo publicar');
    }

    forumMessage.value = '';
    activeHashtag = '';
    await loadForumPosts();
  } catch (error) {
    alert(error.message);
  } finally {
    publishForumBtn.disabled = false;
  }
}

async function toggleLike(postId) {
  try {
    const response = await fetch(`/api/forum/posts/${postId}/like`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        user_id: currentUser?.id
      })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'No se pudo actualizar el like');
    }

    await loadForumPosts();
  } catch (error) {
    alert(error.message);
  }
}

async function addReply(postId, message) {
  const trimmed = message.trim();
  if (!trimmed) return;

  try {
    const response = await fetch(`/api/forum/posts/${postId}/replies`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        user_id: currentUser?.id,
        message: trimmed
      })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'No se pudo enviar la respuesta');
    }

    await loadForumPosts();
  } catch (error) {
    alert(error.message);
  }
}

function renderNotifications(notifications) {
  if (!notificationList) return;

  notificationList.innerHTML = '';

  if (!notifications.length) {
    const emptyState = document.createElement('div');
    emptyState.className = 'notification-empty-state';
    emptyState.textContent = 'No tienes notificaciones nuevas por el momento.';
    notificationList.appendChild(emptyState);
    return;
  }

  notifications.forEach((notification) => {
    const item = document.createElement('article');
    item.className = `notification-item ${notification.read ? '' : 'unread'}`;

    const title = document.createElement('strong');
    title.textContent = notification.title;

    const message = document.createElement('p');
    message.textContent = notification.message;

    const meta = document.createElement('div');
    meta.className = 'notification-meta';

    const info = document.createElement('span');
    info.textContent = `${notification.type || 'info'} • ${notification.priority || 'normal'}`;

    const time = document.createElement('span');
    time.textContent = formatRelativeTime(notification.created_at);

    meta.append(info, time);

    item.append(title, message, meta);

    if (!notification.read) {
      const readBtn = document.createElement('button');
      readBtn.type = 'button';
      readBtn.className = 'ghost-btn small-btn';
      readBtn.textContent = 'Marcar leída';
      readBtn.addEventListener('click', async () => {
        await markNotificationRead(notification.id);
      });
      item.appendChild(readBtn);
    }

    notificationList.appendChild(item);
  });
}

async function loadNotifications() {
  try {
    const response = await fetch(`/api/notifications?user_id=${currentUser?.id}`);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'No se pudieron cargar las notificaciones');
    }

    const notifications = data.notifications || [];
    renderNotifications(notifications);

    const unreadCount = notifications.filter((item) => !item.read).length;
    if (notificationBadge) {
      notificationBadge.textContent = unreadCount;
      notificationBadge.style.display = unreadCount ? 'inline-grid' : 'none';
    }
  } catch (error) {
    if (notificationList) {
      notificationList.innerHTML = `<div class="notification-empty-state">${error.message}</div>`;
    }
  }
}

async function markNotificationRead(notificationId) {
  try {
    const response = await fetch(`/api/notifications/${notificationId}/read`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        user_id: currentUser?.id
      })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'No se pudo marcar la notificación');
    }

    await loadNotifications();
  } catch (error) {
    alert(error.message);
  }
}

async function markAllNotificationsRead() {
  try {
    const response = await fetch('/api/notifications/read-all', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        user_id: currentUser?.id
      })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'No se pudo actualizar las notificaciones');
    }

    await loadNotifications();
  } catch (error) {
    alert(error.message);
  }
}

logoutBtn?.addEventListener('click', () => {
  localStorage.removeItem('currentUser');
  window.location.href = 'login.html';
});

publishForumBtn?.addEventListener('click', publishForumPost);
forumMessage?.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
    publishForumPost();
  }
});

forumPostList?.addEventListener('click', async (event) => {
  const button = event.target.closest('button');
  if (!button) return;

  const postId = Number(button.dataset.postId);

  if (button.dataset.action === 'like') {
    await toggleLike(postId);
    return;
  }

  if (button.dataset.action === 'reply-toggle') {
    const replyBox = document.getElementById(`reply-box-${postId}`);
    replyBox?.classList.toggle('hidden');
    return;
  }

  if (button.dataset.action === 'submit-reply') {
    const replyBox = document.getElementById(`reply-box-${postId}`);
    const textarea = replyBox?.querySelector('textarea');
    await addReply(postId, textarea?.value || '');
    replyBox?.classList.add('hidden');
    return;
  }

  if (button.dataset.action === 'cancel-reply') {
    const replyBox = document.getElementById(`reply-box-${postId}`);
    const textarea = replyBox?.querySelector('textarea');
    if (textarea) textarea.value = '';
    replyBox?.classList.add('hidden');
  }
});

forumFilterChips?.addEventListener('click', (event) => {
  const chip = event.target.closest('button[data-hashtag]');
  if (!chip) return;

  activeHashtag = chip.dataset.hashtag || '';
  loadForumPosts();
});

notificationToggle?.addEventListener('click', (event) => {
  event.stopPropagation();
  notificationPanel?.classList.toggle('hidden');
  notificationToggle?.setAttribute('aria-expanded', String(!notificationPanel?.classList.contains('hidden')));
});

markAllReadBtn?.addEventListener('click', markAllNotificationsRead);

document.addEventListener('click', (event) => {
  if (!notificationPanel || !notificationToggle) return;

  if (!notificationPanel.contains(event.target) && !notificationToggle.contains(event.target)) {
    notificationPanel.classList.add('hidden');
    notificationToggle.setAttribute('aria-expanded', 'false');
  }
});

loadForumPosts();
loadNotifications();
