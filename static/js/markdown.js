/**
 * Markdown 渲染工具（代码块高亮 + 表格 + XSS 过滤）
 */

const ANSWER_LINE_THRESHOLD = 20;

/** 配置 marked：启用 GFM（表格、代码块等） */
function initMarked() {
    if (typeof marked === 'undefined') return;
    marked.setOptions({
        gfm: true,
        breaks: true,
        headerIds: false,
        mangle: false,
    });
    marked.use({
        renderer: {
            code(arg) {
                const text = typeof arg === 'object' ? arg.text : arg;
                const lang = (typeof arg === 'object' ? arg.lang : arguments[1] || '').trim();
                let highlighted = text;
                if (typeof hljs !== 'undefined') {
                    if (lang && hljs.getLanguage(lang)) {
                        highlighted = hljs.highlight(text, { language: lang }).value;
                    } else {
                        highlighted = hljs.highlightAuto(text).value;
                    }
                }
                const langClass = lang ? ` language-${lang}` : '';
                return `<pre><code class="hljs${langClass}">${highlighted}</code></pre>`;
            },
        },
    });
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * 从 answer-block 中读取原始 Markdown 文本
 */
function getAnswerSource(block) {
    const script = block?.querySelector('script.answer-json-source');
    if (script) {
        try {
            return JSON.parse(script.textContent);
        } catch (_) {
            return script.textContent || '';
        }
    }
    return '';
}

/**
 * 将 Markdown 转为安全的 HTML
 */
function renderMarkdown(markdown) {
    if (!markdown || !String(markdown).trim()) {
        return '<p class="text-gray-400 italic">（暂无内容）</p>';
    }
    const text = String(markdown);
    try {
        if (typeof marked === 'undefined') {
            return `<div class="answer-plain">${escapeHtml(text)}</div>`;
        }
        initMarked();
        const raw = marked.parse(text);
        if (typeof DOMPurify !== 'undefined') {
            const clean = DOMPurify.sanitize(raw, {
                ADD_TAGS: ['pre', 'code', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'h1', 'h2', 'h3', 'ul', 'ol', 'li', 'p', 'br', 'strong', 'em', 'blockquote'],
                ADD_ATTR: ['class', 'colspan', 'rowspan'],
            });
            if (!clean.trim()) {
                return `<div class="answer-plain">${escapeHtml(text)}</div>`;
            }
            return clean;
        }
        return raw;
    } catch (err) {
        console.warn('Markdown 渲染失败，使用纯文本显示', err);
        return `<div class="answer-plain">${escapeHtml(text)}</div>`;
    }
}

/**
 * 渲染单个答案预览区域
 */
function renderMarkdownElement(el) {
    if (!el) return;
    const block = el.closest('.answer-block');
    const source = getAnswerSource(block) || el.dataset.markdown || '';

    let markdown = source;
    if (typeof source === 'string' && source.startsWith('"')) {
        try {
            markdown = JSON.parse(source);
        } catch (_) {
            markdown = source;
        }
    }

    el.innerHTML = renderMarkdown(markdown);
    el.dataset.rendered = 'true';
}

/** 初始化页面上所有答案预览 */
function initAllAnswerPreviews() {
    document.querySelectorAll('.answer-block').forEach((block) => {
        const preview = block.querySelector('.answer-preview');
        if (preview) {
            renderMarkdownElement(preview);
        }
    });
}

/** 更新编辑框的预览面板 */
function updateAnswerPreview() {
    const textarea = document.getElementById('field-answer');
    const preview = document.getElementById('answer-preview');
    if (!textarea || !preview) return;
    preview.innerHTML = renderMarkdown(textarea.value);
}

/** 切换编辑/预览 Tab */
function switchAnswerTab(tab) {
    const writePanel = document.getElementById('answer-write-panel');
    const previewPanel = document.getElementById('answer-preview-panel');
    document.querySelectorAll('.answer-tab').forEach((btn) => {
        btn.classList.toggle('active', btn.dataset.tab === tab);
    });
    if (tab === 'preview') {
        updateAnswerPreview();
        writePanel.classList.add('hidden');
        previewPanel.classList.remove('hidden');
    } else {
        writePanel.classList.remove('hidden');
        previewPanel.classList.add('hidden');
    }
}

/** 重置编辑 Tab 为「编辑」状态 */
function resetAnswerTab() {
    switchAnswerTab('write');
}

/** 展开/收起列表中的长答案（≥20 行） */
function toggleAnswer(id) {
    const card = document.getElementById(`card-${id}`);
    if (!card) return;
    const block = card.querySelector('.answer-block');
    const preview = card.querySelector('.answer-preview');
    const btn = card.querySelector('.answer-toggle-btn');
    if (!block || !preview || block.dataset.long !== 'true') return;

    const expanded = block.dataset.expanded === 'true';
    block.dataset.expanded = expanded ? 'false' : 'true';
    preview.classList.toggle('answer-collapsed', expanded);
    preview.classList.toggle('answer-expanded', !expanded);
    if (btn) {
        btn.textContent = expanded ? '展开全文' : '收起';
    }
}

document.addEventListener('DOMContentLoaded', initAllAnswerPreviews);
