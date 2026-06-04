# Awesome Skills

A curated collection of reusable [Claude Code skills](https://docs.anthropic.com/en/docs/claude-code/skills) — slash commands that extend Claude Code with custom workflows.

## What are Skills?

Skills are Markdown files stored in `.claude/skills/` that define custom slash commands for Claude Code. Each skill is a prompt template that Claude executes when you type `/<skill-name>` in the chat.

## Skills

| Skill | Description |
|-------|-------------|
| _(more coming soon)_ | |

## Usage

Copy any skill file into your project's `.claude/skills/` directory (or the global `~/.claude/skills/` for cross-project use), then invoke it in Claude Code:

```
/<skill-name>
```

## Structure

```
awesome-skills/
└── skills/
    └── <skill-name>.md   # one file per skill
```

## Contributing

1. Fork this repo
2. Add your skill under `skills/`
3. Update the table above
4. Open a PR

## License

MIT
