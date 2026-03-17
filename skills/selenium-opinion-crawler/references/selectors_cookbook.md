# Selector cookbook

Use this file only when the generic extractor is too noisy.

## Fallback order

1. `--css-target` if the main content container is known.
2. `--wait-for-selector` if the page is dynamic and the DOM is not stable at first render.
3. `--css-title`, `--css-author`, `--css-published-at` for precise metadata.
4. Generic extractor if none of the above are available.

## Suggested patterns

- Main article body: `.article`, `.content`, `article`, `[data-testid="article"]`
- Comment list container: `.comment-list`, `.comments`, `[data-testid="comments"]`
- Publish time: `time`, `.publish-time`, `.date`, `[datetime]`

## Safe usage notes

- Avoid brittle nth-child selectors.
- Prefer semantic classes, `article`, `time`, or `data-*` hooks.
- Capture a screenshot in your own workflow if DOM changes are frequent.
