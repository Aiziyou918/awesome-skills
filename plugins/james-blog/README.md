# james-blog

给 Hexo 博客 [James的成长之路](https://james-blog.top) 写新文章的 skill：生成 `_posts` Markdown、做封面、把 Mermaid 转成图、打水印，并上传到 Cloudflare R2。

密钥**只保存在本机** `~/.james-blog/config.json`。首次使用从 PicGo 的 `aws-s3` 配置导入，不会提交到 git。

## Usage

```
/james-blog <文章主题>
```

Examples:

```
/james-blog Kimi K3 的 MoE 路由
/james-blog 把这段笔记写成博客，封面用 AI 生成
```

## First-time setup

在 skill 目录执行：

```bash
pip install -r skills/james-blog/scripts/requirements.txt
python skills/james-blog/scripts/james_blog.py init --from-picgo
python skills/james-blog/scripts/james_blog.py doctor
```

没有 PicGo 时手动传入 R2 字段（不要把 Secret 发到公开 issue）：

```bash
python skills/james-blog/scripts/james_blog.py init \
  --access-key-id <id> \
  --secret-access-key <secret> \
  --endpoint https://<accountid>.r2.cloudflarestorage.com \
  --bucket james-blog-imgs
```

## What it does

1. 按现有文章格式写入 `I:\Blog\source\_posts`
2. 封面：知名公开图 / AI 生图 / SVG+PNG 兜底
3. 右下角水印「James的成长之路」（字体默认方正舒体）
4. Mermaid 渲染成 PNG 再上传（博客主题不渲染 mermaid）
5. 对象键 `imgs/{md5}.{ext}`，公开 URL `https://imgs.james-blog.top/...`

## Installation

```bash
claude plugin install https://github.com/Aiziyou918/awesome-skills --plugin james-blog
```

Cursor：把 `skills/james-blog/` 拷到 `~/.cursor/skills/james-blog/`。

## License

MIT
