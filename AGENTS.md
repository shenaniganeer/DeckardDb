# DeckardDb — agent context

This project runs Turbine (plugin `turbine@turbine-live`, settings in `turbine.toml`).
`turbine run help` lists its documentation.

## Work in a checkout of your own

Branch from `origin/main` in a job checkout under `.claude/worktrees/`, never in the main checkout:

    git fetch origin main
    git worktree add -b worktree-<name> .claude/worktrees/<name> origin/main

Open a pull request from the job checkout, merge it, then fast-forward the main checkout.

## The docket

The project's findings, features and plans are in `records/docket/`; `/docket`, `/docket-fix` and
`/arc-launch` work it.
