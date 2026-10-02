# Awesome Skills

A curated collection of [Claude Code plugins](https://docs.anthropic.com/en/docs/claude-code/plugins), each providing one or more reusable skills (slash commands).

## Plugins

| Plugin | Skill | Description |
|--------|-------|-------------|
| [impl-report](plugins/impl-report) | `/impl-report` | Generate a detailed implementation report with code excerpts and Mermaid diagrams |
| [james-blog](plugins/james-blog) | `/james-blog` | Write Hexo posts for James的成长之路: covers, Mermaid-to-image, watermark, Cloudflare R2 |
| [product-reel](plugins/product-reel) | `/product-reel` | Launch promos and timely social clips as one deterministic HTML film |
| [story-reel](plugins/story-reel) | `/story-reel` | One story idea in, one film out (cartoon, pixel, paper halftone) |

## Installation

Install a single plugin:

```bash
claude plugin install https://github.com/Aiziyou918/awesome-skills --plugin <plugin-name>
```

Example:

```bash
claude plugin install https://github.com/Aiziyou918/awesome-skills --plugin impl-report
```

## Structure

```
awesome-skills/
├── plugins/
│   └── <plugin-name>/
│       ├── .claude-plugin/
│       │   └── plugin.json
│       ├── skills/
│       │   └── <skill-name>/
│       │       └── SKILL.md
│       ├── LICENSE
│       └── README.md
└── README.md
```

## Contributing

1. Fork this repo
2. Create a new plugin directory under `plugins/` following the structure above
3. Update the table in this README
4. Open a PR

## License

MIT
