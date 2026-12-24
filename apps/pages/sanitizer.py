import nh3

ALLOWED_TAGS = {
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'p', 'div', 'span', 'br', 'hr', 'section', 'article', 'aside', 'header', 'footer', 'figure', 'figcaption',
    'a', 'strong', 'b', 'em', 'i', 'u', 's', 'mark', 'small', 'sub', 'sup', 'code', 'pre', 'blockquote',
    'ul', 'ol', 'li', 'dl', 'dt', 'dd',
    'img',
    'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'caption', 'colgroup', 'col',
    'button', 'details', 'summary',
}

ALLOWED_ATTRIBUTES = {
    '*': {
        'class', 'id', 'style', 'title', 'role',
        'aria-label', 'aria-hidden', 'aria-expanded', 'aria-controls',
        'aria-valuenow', 'aria-valuemin', 'aria-valuemax',
        'data-bs-toggle', 'data-bs-target', 'data-bs-parent', 'data-bs-dismiss',
        'data-gjs-type',
    },
    'a': {'href', 'target', 'download'},
    'img': {'src', 'alt', 'width', 'height', 'loading'},
    'details': {'open'},
    'table': {'border', 'cellpadding', 'cellspacing'},
    'td': {'colspan', 'rowspan', 'scope'},
    'th': {'colspan', 'rowspan', 'scope'},
    'col': {'span'},
    'button': {'type', 'disabled'},
}


def sanitize_html(raw_html: str) -> str:
    if not raw_html:
        return ''
    return nh3.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes={'http', 'https', 'mailto', 'tel'},
        link_rel='noopener noreferrer',
    )
