# hegota-gas-analysis

Reports and dashboards on repricings and gas in the Hegota fork, published at https://misilva73.github.io/hegota-gas-analysis/.

## Layout

- `repricings/<eip>/`: one folder per EIP, with its pricing and benchmarking reports. A folder with a gas fit, such as `repricings/eip-8151/`, also holds its configs, inputs and `evm-gasfit` outputs, an overview page (`index.md`), a methodology page, and a README on how to reproduce it. READMEs are not rendered as pages.
- `frames-state-gas/`: how frames should follow the EIP-8037 state gas model, now and in a later fork.
- `block-sim/`: block simulation code, tests and results. Its data is fetched from ClickHouse and is not committed.
- `_quarto.yml`, `index.qmd`, `reports.qmd`, `site/`: the website. The config lists which files become pages and sets the navbar. The landing page has one card per analysis section, linking to that section's overview page.
- `.github/workflows/pages.yml`: builds the site with Quarto and deploys it to GitHub Pages on every push to `main`.

## Adding a report or dashboard

1. Put it in its analysis folder as `.md` or `.qmd`, with front matter holding `title`, `date` and `categories`. A repricing report also needs `eip-name` (the EIP's title), `status` (`plan`, `initial-results` or `final-results`) and `art` (the key of a drawing in `repricings/_status-cards.ejs`), and its first category must be the EIP number: the repricings overview (`repricings/index.qmd`) uses these for its card.
2. If it lives in a new top-level folder, add that folder to `project.render` in `_quarto.yml`, and add a card for it to the `listing.contents` in `index.qmd`, with a `title`, a `description` and the `path` of the section's overview page. Also add the folder to the `listing.contents` in `reports.qmd`, the index of all reports that a report's tags link to.
3. Add it to the navbar in `_quarto.yml`, under the menu for its folder. The navbar has one menu per top-level analysis folder; a new folder gets a new menu.

Pages that run Python must not depend on data that CI cannot reach. Either read small, committed summary files, or render the page locally so that its outputs are cached in `_freeze/`, then commit `_freeze/`.

## Previewing locally

Install [Quarto](https://quarto.org/docs/get-started/), then run `quarto preview` from the repo root.
