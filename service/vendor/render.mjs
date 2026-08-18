// Markdown → HTML 渲染器（零依赖，支持本课程使用的语法子集）
// 用法: node render.mjs <courseRoot>
import { readFileSync, writeFileSync, readdirSync, existsSync } from "node:fs";
import { join, basename } from "node:path";

const root = process.argv[2];
const course = JSON.parse(readFileSync(join(root, "course.json"), "utf8"));

function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

// 行内语法：`code`、**bold**、[text](url)
function inline(s) {
  let out = escapeHtml(s);
  out = out.replace(/`([^`]+)`/g, (_, c) => `<code>${c}</code>`);
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\[([^\]]+)\]\((https?:[^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  return out;
}

function slug(i) { return `h-${i}`; }

function renderMarkdown(md) {
  const lines = md.split("\n");
  const html = [];
  const toc = [];
  let i = 0, hCounter = 0, inFence = false, fenceLang = "", fenceBuf = [];

  const flushParagraph = (buf) => {
    if (buf.length) { html.push(`<p>${inline(buf.join(" "))}</p>`); buf.length = 0; }
  };
  let para = [];
  let listType = null, listBuf = [];
  const flushList = () => {
    if (listBuf.length) {
      html.push(`<${listType}>${listBuf.map((li) => `<li>${inline(li)}</li>`).join("")}</${listType}>`);
      listBuf = []; listType = null;
    }
  };

  while (i < lines.length) {
    const line = lines[i];
    const fenceMatch = line.match(/^```(\w*)\s*$/);
    if (fenceMatch) {
      if (!inFence) { flushParagraph(para); flushList(); inFence = true; fenceLang = fenceMatch[1]; fenceBuf = []; }
      else {
        inFence = false;
        if (fenceLang === "mermaid") {
          html.push(`<div class="mermaid">${escapeHtml(fenceBuf.join("\n"))}</div>`);
        } else {
          html.push(`<pre class="code"><code class="lang-${fenceLang || "text"}">${escapeHtml(fenceBuf.join("\n"))}</code></pre>`);
        }
      }
      i++; continue;
    }
    if (inFence) { fenceBuf.push(line); i++; continue; }

    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) {
      flushParagraph(para); flushList();
      const level = h[1].length, text = h[2].trim();
      const id = slug(++hCounter);
      if (level === 2) toc.push({ id, text });
      html.push(`<h${level} id="${id}">${inline(text)}</h${level}>`);
      i++; continue;
    }

    if (/^>\s?/.test(line)) {
      flushParagraph(para); flushList();
      const buf = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) { buf.push(lines[i].replace(/^>\s?/, "")); i++; }
      html.push(`<blockquote>${buf.map((b) => `<p>${inline(b)}</p>`).join("")}</blockquote>`);
      continue;
    }

    if (/^\|.*\|$/.test(line.trim())) {
      flushParagraph(para); flushList();
      const rows = [];
      while (i < lines.length && /^\|.*\|$/.test(lines[i].trim())) { rows.push(lines[i].trim()); i++; }
      const parseRow = (r) => r.replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const head = parseRow(rows[0]);
      const body = rows.slice(2); // 跳过分隔行
      html.push(
        `<table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead>` +
        `<tbody>${body.map((r) => `<tr>${parseRow(r).map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`
      );
      continue;
    }

    const ul = line.match(/^[-*]\s+(.*)$/);
    const ol = line.match(/^\d+\.\s+(.*)$/);
    if (ul || ol) {
      flushParagraph(para);
      const t = ul ? "ul" : "ol";
      if (listType && listType !== t) flushList();
      listType = t;
      listBuf.push((ul || ol)[1].trim());
      i++; continue;
    }
    flushList();

    if (!line.trim()) { flushParagraph(para); i++; continue; }
    para.push(line.trim()); i++;
  }
  flushParagraph(para); flushList();
  return { body: html.join("\n"), toc };
}

function pageTemplate({ title, body, toc, prev, next }) {
  const tocHtml = toc.length
    ? `<nav class="toc" aria-label="本章目录"><h2>本章目录</h2><ol>${toc.map((t) => `<li><a href="#${t.id}">${escapeHtml(t.text)}</a></li>`).join("")}</ol></nav>`
    : "";
  const nav = `<nav class="chapter-nav">
    <span>${prev ? `<a href="${prev.href}">← ${escapeHtml(prev.title)}</a>` : `<a href="../index.html">← 返回课程首页</a>`}</span>
    <span>${next ? `<a href="${next.href}">${escapeHtml(next.title)} →</a>` : `<a href="../index.html">返回课程首页 →</a>`}</span>
  </nav>`;
  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escapeHtml(title)} · ${escapeHtml(course.title)}</title>
<link rel="stylesheet" href="../assets/course.css">
</head>
<body>
<header class="site-header"><a href="../index.html">${escapeHtml(course.title)}</a></header>
<main class="chapter">
${tocHtml}
<article>
${body}
</article>
${nav}
</main>
<script src="../assets/mermaid.min.js"></script>
<script>mermaid.initialize({ startOnLoad: true, theme: "dark" });</script>
<script src="../assets/course.js" defer></script>
</body>
</html>
`;
}

// 渲染所有存在 markdown 的章节
const available = course.lessons.filter((l) => existsSync(join(root, l.markdown)));
for (let idx = 0; idx < available.length; idx++) {
  const lesson = available[idx];
  const md = readFileSync(join(root, lesson.markdown), "utf8");
  const { body, toc } = renderMarkdown(md);
  const prev = idx > 0 ? { href: basename(available[idx - 1].href), title: `第 ${available[idx - 1].number} 章` } : null;
  const next = idx < available.length - 1 ? { href: basename(available[idx + 1].href), title: `第 ${available[idx + 1].number} 章` } : null;
  writeFileSync(join(root, lesson.href), pageTemplate({ title: lesson.title, body, toc, prev, next }));
  console.log(`rendered ${lesson.href}`);
}

// 课程首页：已生成章节可点击，计划章节置灰展示
const allLessons = [
  ...course.lessons.map((l) => ({ ...l, ready: true })),
  ...(course.plannedLessons || []).map((l) => ({ ...l, ready: false })),
].sort((a, b) => a.number - b.number);
const cards = allLessons.map((l) => {
  return `<li class="lesson-card ${l.ready ? "" : "lesson-pending"}">
    ${l.ready ? `<a href="${l.href}">` : "<span>"}
      <strong>第 ${l.number} 章 ${escapeHtml(l.title)}</strong>
      <em>${escapeHtml(l.summary)}</em>
    ${l.ready ? "</a>" : "</span>"}
  </li>`;
}).join("\n");
// 参考资料：reference/*.md → reference/*.html，首页挂入口
let referenceHtml = "";
const refDir = join(root, "reference");
if (existsSync(refDir)) {
  const refFiles = readdirSync(refDir).filter((f) => f.endsWith(".md"));
  const refLinks = [];
  for (const f of refFiles) {
    const md = readFileSync(join(refDir, f), "utf8");
    const { body, toc } = renderMarkdown(md);
    const outName = f.replace(/\.md$/, ".html");
    const refTitle = (md.match(/^#\s+(.+)$/m) || [null, f])[1];
    writeFileSync(join(refDir, outName), pageTemplate({
      title: refTitle, body, toc,
      prev: { href: "../index.html", title: "返回课程首页" },
      next: null,
    }));
    refLinks.push(`<li class="lesson-card"><a href="reference/${outName}"><strong>${escapeHtml(refTitle)}</strong><em>全课核心术语速查</em></a></li>`);
    console.log(`rendered reference/${outName}`);
  }
  if (refLinks.length) {
    referenceHtml = `<h2>参考资料</h2><ol class="lesson-list">${refLinks.join("\n")}</ol>`;
  }
}
const modules = (course.modules || []).map((m) => m.name);
const indexHtml = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escapeHtml(course.title)}</title>
<link rel="stylesheet" href="assets/course.css">
</head>
<body>
<main class="home">
<h1>${escapeHtml(course.title)}</h1>
<p class="subtitle">${escapeHtml(course.subtitle)}</p>
<p class="desc">${escapeHtml(course.description)}</p>
${modules.map((m) => `<p class="module-tag">${escapeHtml(m)}</p>`).join("")}
<h2>章节目录</h2>
<ol class="lesson-list">
${cards}
</ol>
${referenceHtml}
</main>
</body>
</html>
`;
writeFileSync(join(root, "index.html"), indexHtml);
console.log("rendered index.html");
