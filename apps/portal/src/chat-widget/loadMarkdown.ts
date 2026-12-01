/** The markdown renderer, loaded on demand.
 *
 * react-markdown and its micromark parser are a large part of the bundle and
 * only the chat uses them, so they are split into their own chunk instead of
 * delaying the dashboard on every sign-in. The chat starts loading it when the
 * panel opens; import() caches the module, so calling this again is free.
 */
export const loadMarkdown = () => import('./MarkdownMessage');
