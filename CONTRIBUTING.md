# Contributing

Thanks for improving the Apex Banking AI Assistant. This page covers how to
propose a change. Coding agents: [AGENTS.md](AGENTS.md) has the same rules in
more detail.

## Before you start

- Read the [overview](docs/explanation/overview.md) and the
  [security model](docs/explanation/security-model.md). Consent, delegation and
  the payment step-up are the product; a change must not weaken them.
- Check [known issues](docs/known-issues.md) and open issues so you don't
  repeat work.
- For a design change, write an
  [architecture decision record](docs/decisions/README.md) first and discuss it
  in the pull request.

## Making a change

1. Branch from `development`.
2. Set up the component you're changing: [Run locally](docs/how-to/run-locally.md).
3. Make the change. Keep it to one concern.
4. Run the component's checks (the commands are in [AGENTS.md](AGENTS.md#commands)).
5. Exercise the change end to end; see
   [Verify a deployment](docs/how-to/verify-deployment.md).
6. Update the docs that describe the behaviour, and set their `last_reviewed`
   date. If an interface changed, regenerate its spec (see [AGENTS.md](AGENTS.md#interface-specs)).
7. Add an entry under **Unreleased** in [CHANGELOG.md](CHANGELOG.md).

## Commit messages

Use a type prefix and an imperative summary that says what changes and why:

```text
Fix: Fail a turn that has no MCP tools instead of running the model without them
```

Types: `Feat`, `Fix`, `Perf`, `Build`, `Docs`, `Refactor`, `Test`.

## Pull requests

- Describe the change, why it's needed, and how you tested it.
- Link the issue or ADR it implements.
- Never include secrets, `.env` files or HAR captures. See [SECURITY.md](SECURITY.md).

## Documentation

Docs live in `docs/` and follow [Diátaxis](https://diataxis.fr/) and the
[Google developer documentation style guide](https://developers.google.com/style).
Each page has front matter (`title`, `description`, `audience`, `last_reviewed`)
and one H1. Pull requests run `markdownlint`, Vale and a link check on
Markdown changes.
