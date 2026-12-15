/** Stands in for `@mui/x-data-grid`, which this app never uses (see vite.config.ts).
 *
 * Oxygen UI imports the grid for its ListingTable and re-exports it whole. The
 * ListingTable wraps it in a top-level `styled()` call, which the bundler must
 * assume has side effects, so the grid -- about a sixth of the bundle --
 * shipped to every customer although no page renders it.
 *
 * Fails loudly rather than rendering nothing, so a table added later cannot
 * silently show an empty page: remove the alias before using a data grid.
 */
export function DataGrid(): never {
  throw new Error('@mui/x-data-grid is aliased out of this build -- see vite.config.ts.');
}
