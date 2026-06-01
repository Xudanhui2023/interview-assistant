/**
 * 面试复盘助手 - 前端交互逻辑
 */

// ── Toast 通知 ──────────────────────────────────────────

function showToast(message, type = 'info') {
    const existing = document.querySelector('.toast');
    if (existing) existing.remove();

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(1rem)';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ── 模态框 ──────────────────────────────────────────────

function openModal(record = null) {
    const modal = document.getElementById('record-modal');
    const title = document.getElementById('modal-title');
    const form = document.getElementById('record-form');

    form.reset();
    document.getElementById('record-id').value = '';
    resetAnswerTab();

    if (record) {
        title.textContent = '编辑面试记录';
        document.getElementById('record-id').value = record.id;
        document.getElementById('field-company').value = record.company || '';
        document.getElementById('field-position').value = record.position || '';
        document.getElementById('field-date').value = record.date || '';
        document.getElementById('field-category').value = record.category || '';
        document.getElementById('field-question').value = record.question || '';
        document.getElementById('field-answer').value = record.answer || '';
        document.getElementById('field-tags').value = record.tags || '';
        updateAnswerPreview();
    } else {
        title.textContent = '新增面试记录';
        document.getElementById('field-date').value = new Date().toISOString().split('T')[0];
    }

    modal.classList.remove('hidden');
    document.body.style.overflow = 'hidden';
}

function closeModal() {
    const modal = document.getElementById('record-modal');
    if (modal) {
        modal.classList.add('hidden');
        document.body.style.overflow = '';
    }
}

function closeViewModal() {
    const modal = document.getElementById('view-modal');
    if (modal) {
        modal.classList.add('hidden');
        document.body.style.overflow = '';
    }
}

// ESC 关闭模态框
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeModal();
        closeViewModal();
    }
});

// ── 查看详情 ──────────────────────────────────────────────

async function viewRecord(id) {
    try {
        const res = await fetch(`/api/interviews/${id}`);
        const record = await res.json();
        if (!res.ok) {
            showToast(record.error || '获取记录失败', 'error');
            return;
        }

        document.getElementById('view-modal-title').textContent = record.question;

        const metaEl = document.getElementById('view-modal-meta');
        metaEl.innerHTML = '';
        const badges = [
            record.company && `<span class="badge badge-blue">${escapeHtml(record.company)}</span>`,
            record.position && `<span class="badge badge-gray">${escapeHtml(record.position)}</span>`,
            record.category && `<span class="badge badge-purple">${escapeHtml(record.category)}</span>`,
            record.date && `<span class="text-xs text-gray-400">${escapeHtml(record.date)}</span>`,
        ].filter(Boolean);
        metaEl.innerHTML = badges.join('');

        const answerEl = document.getElementById('view-modal-answer');
        answerEl.innerHTML = renderMarkdown(record.answer || '（未填写）');

        const feedbackEl = document.getElementById('view-modal-feedback');
        if (record.ai_feedback) {
            feedbackEl.classList.remove('hidden');
            feedbackEl.innerHTML = `
                <p class="text-xs font-medium text-blue-700 mb-1">AI 复盘建议 ${record.score != null ? `（${Math.round(record.score)} 分）` : ''}</p>
                <div class="text-sm text-blue-800 markdown-body">${renderMarkdown(record.ai_feedback)}</div>`;
        } else {
            feedbackEl.classList.add('hidden');
            feedbackEl.innerHTML = '';
        }

        document.getElementById('view-modal').classList.remove('hidden');
        document.body.style.overflow = 'hidden';
    } catch (err) {
        showToast('网络错误，请重试', 'error');
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ── 表单提交 ──────────────────────────────────────────────

const recordForm = document.getElementById('record-form');
if (recordForm) {
    recordForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        const id = document.getElementById('record-id').value;
        const data = {
            company: document.getElementById('field-company').value.trim(),
            position: document.getElementById('field-position').value.trim(),
            date: document.getElementById('field-date').value,
            category: document.getElementById('field-category').value.trim(),
            question: document.getElementById('field-question').value.trim(),
            answer: document.getElementById('field-answer').value,
            tags: document.getElementById('field-tags').value.trim(),
        };

        if (!data.question) {
            showToast('请填写面试问题', 'error');
            return;
        }

        const url = id ? `/api/interviews/${id}` : '/api/interviews';
        const method = id ? 'PUT' : 'POST';

        try {
            const res = await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data),
            });
            const result = await res.json();

            if (res.ok) {
                showToast(id ? '更新成功' : '创建成功', 'success');
                closeModal();
                setTimeout(() => location.reload(), 800);
            } else {
                showToast(result.error || '操作失败', 'error');
            }
        } catch (err) {
            showToast('网络错误，请重试', 'error');
        }
    });
}

// ── CRUD 操作 ─────────────────────────────────────────────

async function editRecord(id) {
    try {
        const res = await fetch(`/api/interviews/${id}`);
        const record = await res.json();
        if (res.ok) {
            openModal(record);
        } else {
            showToast(record.error || '获取记录失败', 'error');
        }
    } catch (err) {
        showToast('网络错误，请重试', 'error');
    }
}

async function deleteRecord(id) {
    if (!confirm('确定要删除这条记录吗？')) return;

    try {
        const res = await fetch(`/api/interviews/${id}`, { method: 'DELETE' });
        const result = await res.json();

        if (res.ok) {
            showToast('删除成功', 'success');
            const card = document.getElementById(`card-${id}`);
            if (card) {
                card.style.opacity = '0';
                card.style.transform = 'translateX(1rem)';
                setTimeout(() => card.remove(), 300);
            } else {
                location.reload();
            }
        } else {
            showToast(result.error || '删除失败', 'error');
        }
    } catch (err) {
        showToast('网络错误，请重试', 'error');
    }
}

async function analyzeRecord(id) {
    const btn = document.getElementById(`analyze-btn-${id}`);
    const originalText = btn.textContent;
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> 分析中...';

    try {
        const res = await fetch(`/api/analyze/${id}`, { method: 'POST' });
        const result = await res.json();

        if (res.ok) {
            showToast(`AI 评分：${Math.round(result.score)} 分`, 'success');
            setTimeout(() => location.reload(), 1200);
        } else {
            showToast(result.error || 'AI 分析失败', 'error');
            btn.disabled = false;
            btn.textContent = originalText;
        }
    } catch (err) {
        showToast('网络错误，请重试', 'error');
        btn.disabled = false;
        btn.textContent = originalText;
    }
}
