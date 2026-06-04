# impl-report

A Claude Code skill that generates a detailed implementation report for any feature or module — with inline code excerpts and Mermaid architecture/flow diagrams.

## Usage

```
/impl-report <feature name or module description>
```

Examples:
```
/impl-report authentication flow
/impl-report UserProfile component
/impl-report 支付结算模块
```

The skill will:
1. Explore all relevant files in your codebase
2. Trace the full execution path
3. Write a structured Markdown report (`<feature-name>.md`) with:
   - Architecture overview (Mermaid graph)
   - Data flow / call chain (Mermaid sequence diagrams)
   - Line-by-line core logic analysis
   - Design trade-offs table
   - Edge cases and error handling
   - Dependencies and external contracts

## Installation

```bash
claude plugin install https://github.com/Aiziyou918/awesome-skills --plugin impl-report
```

## License

MIT
