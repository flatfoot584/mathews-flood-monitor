"""Search-engine and link-preview metadata, added after a page is rendered.

Only tags that do not execute (link, meta, JSON-LD data block) are inserted, so the Content-Security-Policy
script hashes computed by safe_template stay valid. Existing titles and descriptions are never overwritten.
"""
import html
import json
import re

from site_config import SITE_NAME, SITE_URL

DESCRIPTIONS = {
    'alerts.html': 'Free phone alerts for coastal and tidal flooding in Blackwater and Mobjack Bay Estates, Mathews County, Virginia. Set up in two minutes with the ntfy app.',
}
# Pages that should not appear in search results (redirect stubs and the duplicate of index.html).
NOINDEX = {'subscribe.html', 'flood_dashboard.html'}


def _meta(html_text, attr, name):
    return re.search(r'<meta\s+%s="%s"\s+content="([^"]*)"' % (attr, re.escape(name)), html_text, re.I)


def inject(page, path):
    """Return `page` with canonical, Open Graph, Twitter and JSON-LD tags before </head>."""
    if '</head>' not in page:
        return page
    canonical = SITE_URL + ('' if path == 'index.html' else path)
    title_match = re.search(r'<title>(.*?)</title>', page, re.S)
    title = html.unescape(title_match.group(1)).strip() if title_match else SITE_NAME
    desc_match = _meta(page, 'name', 'description')
    description = html.unescape(desc_match.group(1)) if desc_match else DESCRIPTIONS.get(path, '')
    tags = []
    if not desc_match and description:
        tags.append('<meta name="description" content="%s">' % html.escape(description, quote=True))
    if path in NOINDEX:
        tags.append('<meta name="robots" content="noindex">')
        tags.append('<link rel="canonical" href="%s">' % html.escape(SITE_URL + ('alerts.html' if path == 'subscribe.html' else ''), quote=True))
        return page.replace('</head>', '\n'.join(tags) + '\n</head>', 1)
    esc = lambda s: html.escape(s, quote=True)
    tags += [
        '<link rel="canonical" href="%s">' % esc(canonical),
        '<meta property="og:site_name" content="%s">' % esc(SITE_NAME),
        '<meta property="og:type" content="website">',
        '<meta property="og:title" content="%s">' % esc(title),
        '<meta property="og:description" content="%s">' % esc(description),
        '<meta property="og:url" content="%s">' % esc(canonical),
        '<meta property="og:image" content="%s">' % esc(SITE_URL + 'assets/icon.svg'),
        '<meta name="twitter:card" content="summary">',
        '<meta name="twitter:title" content="%s">' % esc(title),
        '<meta name="twitter:description" content="%s">' % esc(description),
    ]
    graph = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': title, 'description': description,
             'url': canonical, 'inLanguage': 'en-US',
             'isPartOf': {'@type': 'WebSite', 'name': SITE_NAME, 'url': SITE_URL},
             'about': {'@type': 'Place', 'name': 'Mathews County, Virginia'}}
    data = json.dumps(graph, separators=(',', ':')).replace('<', '\\u003c')
    tags.append('<script type="application/ld+json">%s</script>' % data)
    return page.replace('</head>', '\n'.join(tags) + '\n</head>', 1)
