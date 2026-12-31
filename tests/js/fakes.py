"""Init scripts that replace browser features headless Chromium does not have or that tests must control."""

STANDALONE = """
const realMatchMedia = window.matchMedia.bind(window);
window.matchMedia = (query) => {
    if (query !== '(display-mode: standalone)') return realMatchMedia(query);
    return {matches: true, addEventListener() {}};
};
"""

# The iOS app exposes message handlers; ``posted`` records what the page sends to it.
IOS_HANDLERS = """
window.posted = [];
const handler = {postMessage: (message) => window.posted.push(message)};
window.webkit = {messageHandlers: {'logged-in': handler, 'request-review': handler}};
"""

FAILING_IOS_HANDLERS = """
const handler = {postMessage: () => { throw new Error('app is gone'); }};
window.webkit = {messageHandlers: {'logged-in': handler, 'request-review': handler}};
"""
