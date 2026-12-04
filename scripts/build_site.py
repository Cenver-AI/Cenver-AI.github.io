"""Build only published learning records into the existing static website."""

import argparse
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import quote, unquote, urlsplit

from markdown_it import MarkdownIt
import yaml


ORIGIN = 'https://cenver-ai.github.io'
REPO = 'https://github.com/Cenver-AI/Cenver-AI'
MODULES = {
    'orientation': '应用与起点', 'llm-basics': '文本与模型基础',
    'training-inference': '训练与推理', 'prompt-context': '提示词与上下文',
    'rag': '检索与 RAG', 'tools-agents': '工具与 Agent',
    'eval-delivery': '评估与交付', 'project': '项目实践',
}
TYPES = {'concept': '概念', 'experiment': '实验', 'review': '回顾'}
FEED = r'<!-- learning:start -->.*?<!-- learning:end -->'
EMPTY = '<p class="empty-notes">学习记录正在整理中，发布后会在这里更新。</p>'


class FrontMatterLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in result:
                raise ValueError(f'Invalid or duplicate metadata key: {key}')
            result[key] = self.construct_object(value_node, deep=deep)
        return result


@dataclass
class Entry:
    path: Path
    slug: str
    meta: dict
    body: str

    @property
    def url(self):
        return f'/notes/{quote(self.slug)}/'

    @property
    def module(self):
        return MODULES.get(self.meta['module'], self.meta['module'])


def read_entries(source):
    folder = source / 'content/entries'
    if not folder.is_dir():
        raise ValueError(f'Content directory missing: {folder}')
    entries, drafts = [], set()
    for path in sorted(folder.glob('*/index.md')):
        if path.is_symlink() or path.parent.is_symlink() or not path.resolve().is_relative_to(source):
            raise ValueError(f'Symlink is not an entry: {path}')
        match = re.fullmatch(r'---\r?\n(.*?)\r?\n---(?:\r?\n|$)(.*)', path.read_text(encoding='utf-8-sig'), re.S)
        if not match:
            raise ValueError(f'Missing YAML front matter: {path}')
        meta = yaml.load(match[1], Loader=FrontMatterLoader)
        if not isinstance(meta, dict) or meta.get('status') not in ('draft', 'published'):
            raise ValueError(f'Status must be draft or published: {path}')
        if meta['status'] == 'draft':
            drafts.add(path.resolve())
            continue
        for key in ('title', 'module', 'type', 'summary'):
            if not isinstance(meta.get(key), str) or not meta[key].strip():
                raise ValueError(f'Published entry needs a nonempty {key}: {path}')
        if not re.fullmatch(r'[a-z][a-z0-9-]*', meta['module']) or meta['type'] not in TYPES:
            raise ValueError(f'Invalid module or type: {path}')
        day = str(meta.get('date', ''))
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
            raise ValueError(f'Date must be YYYY-MM-DD: {path}')
        date.fromisoformat(day)
        meta['date'] = day
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}-[^\s/\\]+', path.parent.name):
            raise ValueError(f'Entry folder must be YYYY-MM-DD-topic: {path}')
        if not match[2].strip():
            raise ValueError(f'Published entry has no body: {path}')
        entries.append(Entry(path.resolve(), path.parent.name, meta, match[2]))
    return sorted(entries, key=lambda e: (e.meta['date'], e.slug), reverse=True), drafts


def source_url(path, source):
    kind = 'tree' if path.is_dir() else 'blob'
    return f'{REPO}/{kind}/main/{quote(path.relative_to(source).as_posix())}'


def render_entry(entry, source, published, drafts, assets):
    md = MarkdownIt('commonmark', {'html': False}).enable('table')
    tokens = md.parse(entry.body)
    heading_ids = {}

    def resolve_url(value, image=False):
        parsed = urlsplit(value)
        if parsed.scheme or parsed.netloc:
            if parsed.scheme not in ('http', 'https', 'mailto', ''):
                raise ValueError(f'Unsupported URL in {entry.path}: {value}')
            return value
        suffix = ('?' + parsed.query if parsed.query else '')
        if not parsed.path:
            return suffix + ('#section-' + parsed.fragment if parsed.fragment else '')
        raw = source / unquote(parsed.path).lstrip('/') if parsed.path.startswith('/') else entry.path.parent / unquote(parsed.path)
        target = raw.resolve()
        if not target.is_relative_to(source) or '.private' in target.relative_to(source).parts or not target.exists():
            raise ValueError(f'Broken or out-of-repository link in {entry.path}: {value}')
        if target in drafts:
            raise ValueError(f'Published entry links to a draft: {value}')
        fragment = parsed.fragment
        if target in published and not image:
            return published[target].url + suffix + ('#section-' + fragment if fragment else '')
        if image and target.is_relative_to(entry.path.parent):
            if raw.is_symlink() or target.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.svg'}:
                raise ValueError(f'Unsupported local image or symlink: {value}')
            relative = Path(entry.slug) / target.relative_to(entry.path.parent)
            assets[relative] = target
            return '/notes/' + quote(relative.as_posix()) + suffix
        url = source_url(target, source)
        if image:
            url = 'https://raw.githubusercontent.com/Cenver-AI/Cenver-AI/main/' + quote(target.relative_to(source).as_posix())
        return url + suffix + ('#' + fragment if fragment else '')

    for i, token in enumerate(tokens):
        if token.type == 'heading_open':
            content = tokens[i + 1].content
            slug = re.sub(r'[^\w\s-]', '', content.lower()).strip().replace(' ', '-') or 'heading'
            occurrence = heading_ids.get(slug, 0)
            heading_ids[slug] = occurrence + 1
            token.attrSet('id', 'section-' + slug + (f'-{occurrence}' if occurrence else ''))
        for child in token.children or []:
            if child.type == 'link_open':
                child.attrSet('href', resolve_url(child.attrGet('href')))
            elif child.type == 'image':
                child.attrSet('src', resolve_url(child.attrGet('src'), image=True))
                child.attrSet('loading', 'lazy')
    return md.renderer.render(tokens, md.options, {})


def card(entry):
    return (f'<a class="resource" href="{entry.url}"><div class="resource-meta">'
            f'<span class="resource-category">{escape(entry.module)} · {TYPES[entry.meta["type"]]}</span>'
            f'<time datetime="{entry.meta["date"]}">{entry.meta["date"]}</time></div>'
            f'<h3>{escape(entry.meta["title"])}</h3><p>{escape(entry.meta["summary"])}</p>'
            '<span class="resource-link">阅读全文</span></a>')


def build(source, site):
    source, site = Path(source).resolve(), Path(site).resolve()
    entries, drafts = read_entries(source)
    index = (site / 'index.html').read_text()
    if len(re.findall(FEED, index, re.S)) != 1:
        raise ValueError('Homepage must have exactly one learning feed marker pair')
    notes = site / 'notes'
    if notes.exists() and (notes.is_symlink() or not (notes / '.generated').is_file()):
        raise ValueError('Refusing to overwrite notes/ without its generated marker')
    prefix, rest = index.split('<main id="main">', 1)
    _, suffix = rest.rsplit('</main>', 1)
    shell = prefix + '<main id="main">{content}</main>' + suffix
    for name in ('styles.css', 'theme.js', 'assets/favicon.svg'):
        shell = shell.replace(f'./{name}', '/' + name)
    for anchor in ('home', 'focus', 'notes', 'about'):
        url = '/' if anchor == 'home' else '/notes/' if anchor == 'notes' else '/#' + anchor
        shell = shell.replace(f'href="#{anchor}"', f'href="{url}"')

    def page(title, description, url, content):
        html = shell.replace('{content}', content)
        html = re.sub(r'<title>.*?</title>', lambda _: f'<title>{escape(title)} · Cenver</title>', html)
        for key, value in (('name="description"', description), ('property="og:title"', title),
                           ('property="og:description"', description), ('property="og:url"', ORIGIN + url)):
            html = re.sub(rf'(<meta {key} content=")[^"]*', lambda m: m[1] + escape(value, quote=True), html)
        return re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m[1] + ORIGIN + url, html)

    pages, assets = {}, {}
    published = {e.path: e for e in entries}
    for entry in entries:
        body = render_entry(entry, source, published, drafts, assets)
        heading = (f'<nav class="article-breadcrumb" aria-label="文章导航"><a href="/notes/">全部记录</a><span>/</span>'
                   f'<a href="/notes/modules/{entry.meta["module"]}/">{escape(entry.module)}</a></nav>'
                   f'<header class="article-heading"><p class="eyebrow">LEARNING IN PUBLIC</p>'
                   f'<h1>{escape(entry.meta["title"])}</h1><p class="article-meta">'
                   f'<time datetime="{entry.meta["date"]}">{entry.meta["date"]}</time> · {TYPES[entry.meta["type"]]}</p>'
                   f'<p class="article-summary">{escape(entry.meta["summary"])}</p></header>')
        content = (f'<article class="container article-page">{heading}<div class="prose">{body}</div>'
                   f'<footer class="article-source"><a href="{source_url(entry.path, source)}" target="_blank" rel="noopener noreferrer">查看 GitHub 原稿与修改记录</a></footer></article>')
        pages[Path(entry.slug) / 'index.html'] = page(entry.meta['title'], entry.meta['summary'], entry.url, content)

    modules = sorted({e.meta['module'] for e in entries})
    module_nav = '<nav class="module-nav" aria-label="按模块阅读"><a href="/notes/">全部</a>' + ''.join(
        f'<a href="/notes/modules/{m}/">{escape(MODULES.get(m, m))}</a>' for m in modules) + '</nav>'
    for module in [None, *modules]:
        selected = entries if module is None else [e for e in entries if e.meta['module'] == module]
        title = '学习记录' if module is None else MODULES.get(module, module)
        url = '/notes/' if module is None else f'/notes/modules/{module}/'
        content = (f'<section class="container archive-page"><p class="eyebrow">LEARNING IN PUBLIC</p><h1>{escape(title)}</h1>'
                   '<p class="archive-intro">从具体问题出发，记录理解、实验与仍待验证的部分。</p>' + module_nav +
                   '<div class="resource-list">' + (''.join(card(e) for e in selected) or EMPTY) + '</div></section>')
        path = Path('index.html') if module is None else Path('modules') / module / 'index.html'
        pages[path] = page(title, 'Cenver 的 AI 应用工程学习与实践记录。', url, content)

    feed = '<div class="resource-list">' + ''.join(card(e) for e in entries[:5]) + '</div>' if entries else EMPTY
    updated_index = re.sub(FEED, lambda _: '<!-- learning:start -->\n' + feed + '\n            <!-- learning:end -->', index, flags=re.S)
    with TemporaryDirectory(prefix='.learning-build-', dir=site) as temporary:
        staging = Path(temporary) / 'notes'
        staging.mkdir()
        for path, html in pages.items():
            destination = staging / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(html, encoding='utf-8')
        for path, asset in assets.items():
            destination = staging / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(asset, destination)
        (staging / '.generated').write_text('Generated by scripts/build_site.py. Do not edit.\n')
        if notes.exists():
            shutil.rmtree(notes)
        shutil.move(str(staging), notes)
        (site / 'index.html').write_text(updated_index, encoding='utf-8')
    return len(entries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='Learning repository checkout')
    args = parser.parse_args()
    count = build(args.source, Path(__file__).resolve().parent.parent)
    print(f'Built {count} published records; drafts excluded.')
